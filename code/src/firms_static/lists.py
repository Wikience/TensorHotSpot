# (c) A. Trunina, R.A. Rodriges Zalipynis
"""Lists of stationary heat sources found by TensorHotSpot and by each baseline."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .validation import attach_nbr, load_flares, load_gppd, match, sites

# (folder in lists/, file name without extension, table in the results folder, title)
LISTS = [
    ("TensorHotSpot", "tensorhotspot_30d", "validation_detector_30d.csv",
     "TensorHotSpot, 30-day window (main result)"),
    ("TensorHotSpot", "tensorhotspot_90d", "validation_detector_90d.csv",
     "TensorHotSpot, 90-day window"),
    ("TensorHotSpot", "tensorhotspot_noNBR_30d", "validation_detector_nonbr_30d.csv",
     "TensorHotSpot without the NBR feature (ablation), 30-day window"),
    ("Baseline1_GPPD", "gppd_power_plants", "references.csv:power_plant",
     "Baseline 1: Global Power Plant Database, combustion and nuclear plants in the study region"),
    ("Baseline2_WorldBank_flares", "worldbank_flare_sites", "references.csv:flare",
     "Baseline 2: World Bank flare sites in the study region"),
    ("Baseline3_FIRMS_indicators", "firms_indicators_top30", "firms_static_check.csv",
     "Baseline 3: FIRMS detection type and STA layer for the 30 highest-scoring TensorHotSpot locations"),
    ("Baseline4_RandomForest", "random_forest_30d", "validation_rf_baseline.csv",
     "Baseline 4: Random Forest on aggregate features, industrial in both 30-day periods"),
    ("Baseline5_Ma2024", "ma2024_archive_93d", "validation_ma2024_archive.csv",
     "Baseline 5: method of Ma et al., 93-day archive, published thresholds"),
    ("Baseline5_Ma2024", "ma2024_archive_93d_scaled", "validation_ma2024_archive_scaled.csv",
     "Baseline 5: method of Ma et al., 93-day archive, duration thresholds scaled to the archive"),
    ("Baseline5_Ma2024", "ma2024_window_30d", "validation_ma2024_window.csv",
     "Baseline 5: method of Ma et al., 30-day window, duration thresholds scaled to the window"),
]

METHOD_NAMES = ("detector_30d", "detector_nonbr_30d", "detector_90d", "rf_baseline",
                "ma2024_archive", "ma2024_archive_scaled", "ma2024_window")


def references(cfg: dict, region) -> pd.DataFrame:
    gppd = load_gppd(cfg["paths"]["gppd"], region)
    fl = load_flares(cfg["paths"]["flares"], region)
    ref = pd.concat([gppd, fl], ignore_index=True)
    ref.attrs["gppd"], ref.attrs["flares"] = gppd, fl
    return ref


def method_points(name: str, R: Path) -> pd.DataFrame:
    """Locations reported as stationary sources by one method (the rows that enter its list)."""
    if name.startswith("detector"):
        r = pd.read_csv(R / f"{name}.csv")
        r = r[r.industrial].rename(columns={"lat_r": "lat", "lon_r": "lon"})
        return r[["lat", "lon", "p", "p_rf", "p_gmm", "n_days", "day_span", "frp_sum_mean", "night_ratio_mean"]]

    if name == "rf_baseline":
        rf = pd.read_csv(R / "rf_baseline.csv").rename(columns={"lat_r": "lat", "lon_r": "lon"})
        return rf[["lat", "lon", "p"]]

    if name.startswith("ma2024_"):
        m = pd.read_csv(R / f"{name}.csv")
        m = m[m.ihs]
        return m[["lat", "lon", "points_num", "points_num_d", "date_diff", "width_m", "height_m"]].assign(p=np.nan)

    raise ValueError(name)


def validation_table(points: pd.DataFrame, ref: pd.DataFrame, roi_det: pd.DataFrame, roi_tab: pd.DataFrame,
                     V: dict) -> pd.DataFrame:
    """Nearest reference object within V['radius_km'], ROI NBR and 5 km site id of every location."""
    mm = match(points.reset_index(drop=True), ref, V["radius_km"])
    mm = attach_nbr(mm, roi_det, roi_tab)
    mm["site"] = sites(mm.lat.to_numpy(), mm.lon.to_numpy(), V["site_eps_km"])
    return mm


def top30(validation_detector_30d: pd.DataFrame) -> pd.DataFrame:
    return (validation_detector_30d.sort_values(["p", "n_days", "frp_sum_mean"], ascending=False, kind="mergesort")
            .head(30))


def _read_source(R: Path, src: str) -> pd.DataFrame:
    if ":" in src:
        f, typ = src.split(":")
        t = pd.read_csv(R / f)
        return t[t.ref_type == typ].reset_index(drop=True)

    return pd.read_csv(R / src)


def _geojson(df: pd.DataFrame, title: str, color: str) -> dict:
    feats = []
    for rec in df.to_dict("records"):
        props = {"marker-color": color, "marker-size": "small"}
        for k, v in rec.items():
            if k in ("lat", "lon"):
                continue
            if isinstance(v, float) and np.isnan(v):
                v = None
            elif isinstance(v, (np.integer,)):
                v = int(v)
            elif isinstance(v, (np.floating,)):
                v = float(v)
            elif isinstance(v, (np.bool_,)):
                v = bool(v)
            props[k] = round(v, 4) if isinstance(v, float) else v

        feats.append({"type": "Feature", "properties": props,
                      "geometry": {"type": "Point", "coordinates": [round(float(rec["lon"]), 5), round(float(rec["lat"]), 5)]}})

    return {"type": "FeatureCollection", "name": title, "features": feats}


COLORS = {"TensorHotSpot": "#6c3483", "Baseline1_GPPD": "#17202a", "Baseline2_WorldBank_flares": "#f1c40f",
          "Baseline3_FIRMS_indicators": "#1e8449", "Baseline4_RandomForest": "#e67e22", "Baseline5_Ma2024": "#2e86c1"}


def write_lists(R: Path, out: Path, folders=None, log=print) -> list[Path]:
    """Copy the source lists from results folder R into out/<folder>/ as CSV and GeoJSON."""
    written = []
    for folder, name, src, title in LISTS:
        if folders is not None and folder not in folders:
            continue
        f = R / src.split(":")[0]
        if not f.exists():
            log(f"skip {folder}/{name}: {f.name} not found in {R}")
            continue

        df = _read_source(R, src)
        d = out / folder
        d.mkdir(parents=True, exist_ok=True)

        df.to_csv(d / f"{name}.csv", index=False)
        (d / f"{name}.geojson").write_text(json.dumps(_geojson(df, title, COLORS[folder]), ensure_ascii=False,
                                                       separators=(",", ":")), encoding="utf-8")
        written.append(d / f"{name}.csv")
        log(f"{folder}/{name}.csv: {len(df)} rows")

    return written
