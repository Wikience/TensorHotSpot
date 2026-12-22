# (c) A. Trunina, R.A. Rodriges Zalipynis
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import cross_val_score

FEATURES = ["frp_mean", "frp_std", "frp_max", "frp_cv", "n_detections", "n_days", "day_span",
            "daily_frp_std", "night_ratio", "has_consecutive_days", "autocorr_lag1"]


def location_timeseries(det: pd.DataFrame, spatial_eps_deg: float = 0.02) -> pd.DataFrame:
    df = det.copy()
    precision = round(-np.log10(spatial_eps_deg))
    df["lat_r"] = df["latitude"].round(precision)
    df["lon_r"] = df["longitude"].round(precision)
    df["acq_date"] = pd.to_datetime(df["acq_date"])

    rec = []
    for (lat_r, lon_r), g in df.groupby(["lat_r", "lon_r"]):
        g = g.sort_values("acq_date")
        frp = g["frp"].to_numpy()
        days = pd.DatetimeIndex(np.unique(g["acq_date"].dt.date.to_numpy()).astype("datetime64[ns]"))
        daily = g.groupby("acq_date")["frp"].sum()

        mean, std = float(frp.mean()), (float(frp.std()) if len(frp) > 1 else 0.0)
        if len(daily) >= 3:
            ac = float(pd.Series(daily.to_numpy()).autocorr(lag=1))
            ac = 0.0 if np.isnan(ac) else ac
        else:
            ac = 0.0

        rec.append(dict(lat_r=lat_r, lon_r=lon_r, frp_mean=round(mean, 3), frp_std=round(std, 3),
                        frp_max=round(float(frp.max()), 3), frp_cv=round(std / (mean + 1e-9), 3),
                        n_detections=len(g), n_days=len(days),
                        day_span=(g["acq_date"].max() - g["acq_date"].min()).days + 1,
                        daily_frp_std=round(float(daily.std()) if len(daily) > 1 else 0.0, 3),
                        night_ratio=round(float((g["daynight"] == "N").mean()), 3),
                        has_consecutive_days=int(len(days) > 1 and bool(np.any(np.diff(days.values).astype("timedelta64[D]").astype(int) == 1))),
                        autocorr_lag1=round(ac, 3)))

    return pd.DataFrame(rec)


def label_sources(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    ind = (df.n_detections >= 5) & (df.n_days >= 5) & (df.frp_cv < 1.0) & (df.autocorr_lag1 > 0.3)
    fire = (df.n_detections <= 3) | (df.frp_cv > 1.5)

    df["label"] = -1
    df.loc[ind, "label"] = 1
    df.loc[fire & ~ind, "label"] = 0
    return df


def run_rf_baseline(det_p1: pd.DataFrame, det_p2: pd.DataFrame, seed: int = 42):
    ts1 = label_sources(location_timeseries(det_p1))
    lab = ts1[ts1.label >= 0]
    X, y = lab[FEATURES].fillna(0).to_numpy(), lab["label"].to_numpy()

    clf = RandomForestClassifier(n_estimators=200, max_depth=8, n_jobs=-1, random_state=seed, class_weight="balanced")
    cv_f1 = cross_val_score(clf, X, y, cv=5, scoring="f1_weighted")

    from sklearn.model_selection import train_test_split
    X_tr, _, y_tr, _ = train_test_split(X, y, test_size=0.2, random_state=seed, stratify=y)
    clf.fit(X_tr, y_tr)

    ts1["pred_label"] = clf.predict(ts1[FEATURES].fillna(0).to_numpy())
    ts1["p"] = clf.predict_proba(ts1[FEATURES].fillna(0).to_numpy())[:, 1]

    ts2 = label_sources(location_timeseries(det_p2))
    ts2["pred_label"] = clf.predict(ts2[FEATURES].fillna(0).to_numpy())
    ts2["p"] = clf.predict_proba(ts2[FEATURES].fillna(0).to_numpy())[:, 1]

    i1 = ts1[ts1.pred_label == 1][["lat_r", "lon_r", "frp_mean", "p"]]
    i2 = ts2[ts2.pred_label == 1][["lat_r", "lon_r", "frp_mean", "p"]]
    both = i1.merge(i2, on=["lat_r", "lon_r"], suffixes=("_p1", "_p2"))
    both["frp_ratio"] = both.frp_mean_p1 / (both.frp_mean_p2 + 1e-9)
    both["p"] = both.p_p1

    imp = sorted(zip(FEATURES, clf.feature_importances_), key=lambda t: -t[1])
    diag = dict(n_loc_p1=len(ts1), n_loc_p2=len(ts2), n_labeled=len(lab), n_ind_labels=int((y == 1).sum()),
                n_fire_labels=int((y == 0).sum()), cv_f1_mean=float(cv_f1.mean()), cv_f1_std=float(cv_f1.std()),
                n_industrial_p1=len(i1), n_industrial_p2=len(i2), n_both=len(both), importances=imp)
    return both, ts1, diag
