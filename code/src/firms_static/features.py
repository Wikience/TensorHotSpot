# (c) A. Trunina, R.A. Rodriges Zalipynis
from __future__ import annotations

import numpy as np
import pandas as pd


def daily_table(det: pd.DataFrame, spatial_eps_deg: float = 0.02):
    df = det.copy()
    precision = round(-np.log10(spatial_eps_deg))
    df["lat_r"] = df["latitude"].round(precision)
    df["lon_r"] = df["longitude"].round(precision)
    df["acq_date"] = pd.to_datetime(df["acq_date"]).dt.normalize()
    df["is_night"] = (df["daynight"] == "N").astype(int)

    daily = (df.groupby(["lat_r", "lon_r", "acq_date"])
               .agg(frp_sum=("frp", "sum"), frp_mean=("frp", "mean"),
                    n_det=("frp", "count"), night_ratio=("is_night", "mean"))
               .reset_index().sort_values(["lat_r", "lon_r", "acq_date"]))

    locations = daily[["lat_r", "lon_r"]].drop_duplicates().reset_index(drop=True).reset_index(names="location_id")
    daily = daily.merge(locations, on=["lat_r", "lon_r"], how="left")

    dates = pd.DatetimeIndex(sorted(daily["acq_date"].unique()))
    daily["t_idx"] = dates.get_indexer(daily["acq_date"])
    return daily, locations, dates


def basic_tensor(daily, n_loc, n_time):
    X = np.zeros((n_loc, n_time, 4), dtype=float)
    i, j = daily["location_id"].to_numpy(), daily["t_idx"].to_numpy()
    for f, col in enumerate(["frp_sum", "frp_mean", "n_det", "night_ratio"]):
        X[i, j, f] = daily[col].to_numpy()

    return X


EXTENDED_FEATURES = ["frp_sum", "frp_mean", "n_det", "night_ratio", "is_active",
                     "log1p_frp_sum", "frp_delta", "frp_roll3"]


def extended_tensor(daily, n_loc, n_time):
    X = np.zeros((n_loc, n_time, 8), dtype=np.float32)
    i, j = daily["location_id"].to_numpy(), daily["t_idx"].to_numpy()

    X[i, j, 0] = daily["frp_sum"].to_numpy()
    X[i, j, 1] = daily["frp_mean"].to_numpy()
    X[i, j, 2] = daily["n_det"].to_numpy()
    X[i, j, 3] = daily["night_ratio"].to_numpy()
    X[i, j, 4] = (daily["n_det"].to_numpy() > 0).astype(np.float32)
    X[i, j, 5] = np.log1p(daily["frp_sum"].to_numpy())

    frp = X[:, :, 0]
    X[:, 1:, 6] = frp[:, 1:] - frp[:, :-1]

    c = np.cumsum(np.pad(frp.astype(np.float64), ((0, 0), (1, 0))), axis=1)
    k = np.arange(1, n_time + 1)
    lo = np.maximum(k - 3, 0)
    X[:, :, 7] = ((c[:, k] - c[:, lo]) / (k - lo)).astype(np.float32)
    return X


def location_summary(daily: pd.DataFrame, locations: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for loc_id, g in daily.groupby("location_id", sort=True):
        g = g.sort_values("acq_date")
        frp_sum = g["frp_sum"].to_numpy(dtype=float)
        n_days = len(g)
        day_span = int((g["acq_date"].max() - g["acq_date"].min()).days) + 1

        mean = float(frp_sum.mean())
        std = float(frp_sum.std()) if n_days > 1 else 0.0
        if n_days >= 3 and np.std(frp_sum) > 1e-9:
            ac = pd.Series(frp_sum).autocorr(lag=1)
            ac = 0.0 if pd.isna(ac) else float(ac)
        else:
            ac = 0.0

        gaps = np.diff(g["acq_date"].to_numpy()).astype("timedelta64[D]").astype(int) if n_days > 1 else np.array([], dtype=int)
        max_gap = int(gaps.max()) if len(gaps) else 0

        longest, run = 1, 1
        for gap in gaps:
            run = run + 1 if gap == 1 else 1
            longest = max(longest, run)

        rows.append(dict(location_id=loc_id, n_days=n_days, day_span=day_span,
                         days_active_ratio=n_days / (day_span + 1e-9),
                         frp_sum_mean=mean, frp_sum_std=std, frp_sum_cv=std / (mean + 1e-9),
                         frp_sum_max=float(frp_sum.max()),
                         n_det_mean=float(g["n_det"].mean()), night_ratio_mean=float(g["night_ratio"].mean()),
                         autocorr_lag1=ac, max_gap_days=max_gap,
                         has_consecutive_days=int(np.any(gaps == 1)) if len(gaps) else 0,
                         longest_streak=longest, sporadicity=max_gap / (day_span + 1e-9)))

    return pd.DataFrame(rows).merge(locations, on="location_id", how="left")
