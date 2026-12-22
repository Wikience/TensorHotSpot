# (c) A. Trunina, R.A. Rodriges Zalipynis
from __future__ import annotations

import numpy as np
import pandas as pd
from shapely import contains_xy
from sklearn.cluster import DBSCAN
from sklearn.neighbors import BallTree

R_KM = 6371.0088
GPPD_FUELS = ("Gas", "Oil", "Coal", "Petcoke", "Cogeneration", "Biomass", "Waste", "Nuclear")


def load_gppd(csv_path, region, keep_fuels=GPPD_FUELS) -> pd.DataFrame:
    df = pd.read_csv(csv_path, low_memory=False).rename(columns=str.lower)
    df = df[df.latitude.notna() & df.longitude.notna()]
    df = df[contains_xy(region, df.longitude.to_numpy(), df.latitude.to_numpy())]
    df = df[df.primary_fuel.isin(keep_fuels)]

    return pd.DataFrame(dict(lat=df.latitude, lon=df.longitude, ref_type="power_plant",
                             ref_name=df["name"], ref_country=df.country, ref_detail=df.primary_fuel)).reset_index(drop=True)


def load_flares(path, region) -> pd.DataFrame:
    if str(path).lower().endswith(".csv"):
        df = pd.read_csv(path, float_precision="round_trip")
    else:
        xls = pd.ExcelFile(path)
        sheet = next(s for s in xls.sheet_names
                     if any("lat" in str(c).lower() for c in pd.read_excel(xls, sheet_name=s, nrows=3).columns))
        df = pd.read_excel(xls, sheet_name=sheet)

    df.columns = [str(c).strip().lower() for c in df.columns]
    lat = next(c for c in df.columns if "lat" in c); lon = next(c for c in df.columns if "lon" in c)
    df = df[df[lat].notna() & df[lon].notna()]
    df = df[contains_xy(region, df[lon].to_numpy(dtype=float), df[lat].to_numpy(dtype=float))]

    n_rows = len(df)
    country = next((c for c in df.columns if "country" in c), None)

    site = df.drop_duplicates(subset=[lat, lon])
    out = pd.DataFrame(dict(lat=site[lat].astype(float), lon=site[lon].astype(float), ref_type="flare",
                            ref_name="", ref_country=site[country] if country else "", ref_detail=""))
    out.attrs["n_rows"] = n_rows
    return out.reset_index(drop=True)


def nearest(lat, lon, ref: pd.DataFrame):
    tree = BallTree(np.radians(ref[["lat", "lon"]].to_numpy()), metric="haversine")
    d, i = tree.query(np.radians(np.column_stack([lat, lon])), k=1)
    return d[:, 0] * R_KM, i[:, 0]


def match(points: pd.DataFrame, ref: pd.DataFrame, radius_km=5.0, lat="lat", lon="lon") -> pd.DataFrame:
    d, i = nearest(points[lat].to_numpy(), points[lon].to_numpy(), ref)
    out = points.copy()
    out["distance_km"] = d
    out["nearest_type"] = ref["ref_type"].to_numpy()[i]
    out["nearest_name"] = ref["ref_name"].to_numpy()[i]

    out["matched"] = d <= radius_km
    out["ref_type"] = np.where(out["matched"], out["nearest_type"], None)
    return out


def summary(m: pd.DataFrame) -> dict:
    mm = m[m.matched]
    return dict(n_det=len(m), n_match=int(m.matched.sum()), match_rate=float(m.matched.mean()) if len(m) else np.nan,
                mean_km=float(mm.distance_km.mean()) if len(mm) else np.nan,
                median_km=float(mm.distance_km.median()) if len(mm) else np.nan)


def precision_at_k(m: pd.DataFrame, score="p", ks=(10, 20, 50, 100)) -> pd.DataFrame:
    r = m.sort_values(score, ascending=False, kind="mergesort").reset_index(drop=True)
    rows = []
    for k in ks:
        if k > len(r):
            continue
        s_k = r[score].iloc[k - 1]
        above = r[r[score] > s_k]; tied = r[r[score] == s_k]
        take = k - len(above)

        val = {}
        for name, flag in (("precision", r.matched), ("pp", r.ref_type == "power_plant"), ("fl", r.ref_type == "flare")):
            val[name] = (flag[above.index].sum() + take * flag[tied.index].mean()) / k

        rows.append(dict(k=k, precision_at_k=val["precision"], pp_at_k=val["pp"], fl_at_k=val["fl"], tied_at_cut=len(tied)))

    return pd.DataFrame(rows)


def sites(lat, lon, eps_km=5.0) -> np.ndarray:
    if len(lat) == 0:
        return np.array([], dtype=int)
    X = np.radians(np.column_stack([lat, lon]))
    return DBSCAN(eps=eps_km / R_KM, min_samples=1, metric="haversine", algorithm="ball_tree").fit_predict(X)


def cross_cover(a: pd.DataFrame, b: pd.DataFrame, radius_km=5.0) -> np.ndarray:
    if len(b) == 0:
        return np.zeros(len(a), bool)
    d, _ = nearest(a["lat"].to_numpy(), a["lon"].to_numpy(), b)
    return d <= radius_km


def attach_nbr(points: pd.DataFrame, det: pd.DataFrame, rois: pd.DataFrame, max_km=1.0) -> pd.DataFrame:
    out = points.copy()
    tree = BallTree(np.radians(det[["latitude", "longitude"]].to_numpy()), metric="haversine")
    d, i = tree.query(np.radians(out[["lat", "lon"]].to_numpy()), k=1)
    cl = det["cluster"].to_numpy()[i[:, 0]]
    cl = np.where(d[:, 0] * R_KM <= max_km, cl, -1)

    nbr = rois.set_index("cluster")["nbr"]
    out["roi_cluster"] = cl
    out["nbr"] = [nbr.get(c, np.nan) if c >= 0 else np.nan for c in cl]
    return out
