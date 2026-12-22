# (c) A. Trunina, R.A. Rodriges Zalipynis
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from shapely import contains_xy, union_all
from shapely.geometry import box, shape


def north_america_mask(countries_geojson: str | Path, buffer_deg: float = 0.7,
                       bbox=(-180.0, 7.0, -10.0, 84.0)):
    feats = json.loads(Path(countries_geojson).read_text(encoding="utf-8"))["features"]
    na = union_all([shape(f["geometry"]) for f in feats if f["properties"].get("CONTINENT") == "North America"])
    sa = union_all([shape(f["geometry"]) for f in feats if f["properties"].get("CONTINENT") == "South America"])
    return na.buffer(buffer_deg).intersection(box(*bbox)).difference(sa)


def load_firms(csv_path: str | Path, region=None, start: str | None = None, end: str | None = None) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    if start is not None:
        df = df[df["acq_date"] >= start]
    if end is not None:
        df = df[df["acq_date"] <= end]
    if region is not None:
        df = df[contains_xy(region, df["longitude"].to_numpy(), df["latitude"].to_numpy())]

    return df.reset_index(drop=True)


def preprocess(df: pd.DataFrame) -> pd.DataFrame:
    out = df[df["confidence"].isin(["n", "h", "nominal", "high"]) & (df["frp"] > 0)].copy()
    hhmm = out["acq_time"].astype(int).astype(str).str.zfill(4)
    out["t"] = pd.to_datetime(out["acq_date"] + " " + hhmm, format="%Y-%m-%d %H%M", utc=True)
    out = out.drop_duplicates(subset=["latitude", "longitude", "t"])
    return out.sort_values("t", kind="mergesort").reset_index(drop=True)


def window(df: pd.DataFrame, end: str, days: int) -> pd.DataFrame:
    start = (pd.Timestamp(end) - pd.Timedelta(days=days - 1)).strftime("%Y-%m-%d")
    return df[(df["acq_date"] >= start) & (df["acq_date"] <= end)].reset_index(drop=True)


def haversine_km(lat1, lon1, lat2, lon2, r_km: float = 6371.0088):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(np.asarray(lon2) - np.asarray(lon1)) / 2) ** 2
    return 2 * r_km * np.arcsin(np.sqrt(a))
