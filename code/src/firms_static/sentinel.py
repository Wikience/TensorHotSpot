# (c) A. Trunina, R.A. Rodriges Zalipynis
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

R_KM = 6371.0


def dbscan_rois(d: pd.DataFrame, eps_km=30.0, min_samples=3, buffer_km=2.0, max_side_km=50.0):
    d = d.copy()
    d["cluster"] = DBSCAN(eps=eps_km / R_KM, min_samples=min_samples, algorithm="ball_tree",
                          metric="haversine").fit_predict(np.radians(d[["latitude", "longitude"]].to_numpy()))

    rois = []
    for k, g in d[d.cluster >= 0].groupby("cluster"):
        minx, miny, maxx, maxy = g.longitude.min(), g.latitude.min(), g.longitude.max(), g.latitude.max()
        cx, cy = (minx + maxx) / 2, (miny + maxy) / 2

        if (maxx - minx) * 111 > max_side_km or (maxy - miny) * 111 > max_side_km:
            h = max_side_km / 2 / 111.0
            box, capped = (cx - h, cy - h, cx + h, cy + h), True
        else:
            b = buffer_km / 111.0
            box, capped = (minx - b, miny - b, maxx + b, maxy + b), False

        rois.append(dict(cluster=int(k), n_hotspots=len(g), frp_sum=round(float(g.frp.sum()), 1), capped=capped,
                         west=box[0], south=box[1], east=box[2], north=box[3]))

    return d, pd.DataFrame(rois)


def load_roi_windows(path: str | Path):
    """Read one stored ROI file: metadata and the B8A/B12 arrays of every Sentinel-2 item.

    The arrays are exactly what was read from the L2A product for the ROI window (at most
    256 pixels per side, see data/sentinel2/README.md). Items whose read failed carry no arrays.
    """
    with np.load(path) as z:
        meta = json.loads(str(z["meta"]))
        bands = {k: z[k] for k in z.files if k != "meta"}

    return meta, bands


def roi_nbr(rois: pd.DataFrame, windows_dir: str | Path, log=print):
    """Mean NBR of each ROI over all stored Sentinel-2 L2A windows (formula in the paper).

    Reads only local files from windows_dir (one roi_<cluster>.npz per ROI). An offset of 1000
    is subtracted for processing baseline 04.00 or later; pixels with non-positive B8A or B12
    are excluded.
    """
    windows_dir = Path(windows_dir)
    if not windows_dir.is_dir():
        raise FileNotFoundError(f"Local Sentinel-2 windows are missing: {windows_dir}")

    rows = []
    for j, r in enumerate(rois.itertuples(), 1):
        f = windows_dir / f"roi_{int(r.cluster):05d}.npz"
        if not f.is_file():
            raise FileNotFoundError(f"No stored Sentinel-2 windows for ROI {r.cluster}: {f}")

        meta, bands = load_roi_windows(f)
        roi = meta["roi"]
        if not np.allclose([roi["west"], roi["south"], roi["east"], roi["north"]], [r.west, r.south, r.east, r.north],
                           rtol=0, atol=1e-9):
            raise ValueError(f"ROI {r.cluster} differs from the stored window bounds in {f}")

        vals = []
        for it in meta["items"]:
            if it["status"] != "ok":
                continue
            i = it["order"]
            off = 1000.0 if float(it["processing_baseline"]) >= 4.0 else 0.0
            nir, swir = bands[f"b8a_{i:03d}"].astype("f4") - off, bands[f"b12_{i:03d}"].astype("f4") - off

            ok = (nir > 0) & (swir > 0)
            if ok.any():
                vals.append((nir[ok] - swir[ok]) / (nir[ok] + swir[ok]))

        v = np.concatenate(vals) if vals else np.array([], dtype="f4")
        rows.append(dict(cluster=r.cluster, nbr=float(v.mean()) if v.size else np.nan,
                         n_scenes=roi["n_items"], n_px=int(v.size)))

        if j % 500 == 0:
            log(f"{j}/{len(rois)} ROIs")

    return rois.merge(pd.DataFrame(rows, columns=["cluster", "nbr", "n_scenes", "n_px"]), on="cluster", how="left")


def location_nbr(lat, lon, det_clustered: pd.DataFrame, rois: pd.DataFrame, max_km=1.0):
    from sklearn.neighbors import BallTree

    tree = BallTree(np.radians(det_clustered[["latitude", "longitude"]].to_numpy()), metric="haversine")
    d, i = tree.query(np.radians(np.column_stack([lat, lon])), k=1)
    cl = np.where(d[:, 0] * 6371.0088 <= max_km, det_clustered["cluster"].to_numpy()[i[:, 0]], -1)

    nbr = rois.set_index("cluster")["nbr"]
    return cl, np.array([nbr.get(c, np.nan) if c >= 0 else np.nan for c in cl])
