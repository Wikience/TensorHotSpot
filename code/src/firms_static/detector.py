# (c) A. Trunina, R.A. Rodriges Zalipynis
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import silhouette_score
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler

from .tucker import hooi, normalize_tensor

TAB_FEATURES = ["frp_sum_mean", "frp_sum_std", "frp_sum_cv", "frp_sum_max", "n_det_mean",
                "night_ratio_mean", "autocorr_lag1", "longest_streak", "sporadicity"]


@dataclass
class DetectorConfig:
    ranks: tuple = (8, 8, 4)
    hooi_iters: int = 5
    n_components: int = 3
    alpha: float = 0.75
    tau: float = 0.60
    short_penalty: float = 0.65
    seed: int = 42


def latent_separation_score(U_loc, n_components=3, seed=42, n_init=10):
    Z = StandardScaler().fit_transform(U_loc)
    labels = GaussianMixture(n_components=n_components, covariance_type="full",
                             random_state=seed, n_init=n_init).fit_predict(Z)
    return np.nan if len(np.unique(labels)) < 2 else float(silhouette_score(Z, labels))


def weak_labels(summary: pd.DataFrame) -> pd.DataFrame:
    df = summary.copy()
    industrial = ((df.n_days >= 5) & (df.day_span >= 10) & (df.longest_streak >= 3) &
                  (df.night_ratio_mean >= 0.6) & (df.sporadicity <= 0.35) & (df.frp_sum_cv <= 1.2))
    fire = (df.n_days <= 2) & (df.day_span <= 4) & ((df.frp_sum_cv >= 0.8) | (df.frp_sum_max > 15))

    df["seed_label"] = -1
    df.loc[industrial, "seed_label"] = 1
    df.loc[fire & ~industrial, "seed_label"] = 0
    return df


def run_detector(tensor, summary: pd.DataFrame, cfg: DetectorConfig = DetectorConfig(), silhouette=True, nbr=None):
    x = normalize_tensor(tensor)
    ranks = tuple(min(r, n) for r, n in zip(cfg.ranks, x.shape))
    G, Us = hooi(x, ranks, cfg.hooi_iters)
    del x
    U_loc = np.asarray(Us[0])

    res = weak_labels(summary)
    X_tab = res[TAB_FEATURES].fillna(0.0).to_numpy()
    X = np.hstack([U_loc, X_tab])

    if nbr is not None:
        nbr = np.asarray(nbr, dtype=float)
        miss = np.isnan(nbr)
        fill = float(np.nanmedian(nbr)) if (~miss).any() else 0.0
        res["nbr"] = nbr
        X = np.hstack([X, np.where(miss, fill, nbr)[:, None], miss[:, None].astype(float)])

    train = res["seed_label"].to_numpy() >= 0
    rf = RandomForestClassifier(n_estimators=400, max_depth=8, min_samples_leaf=4,
                                class_weight="balanced_subsample", random_state=cfg.seed, n_jobs=-1)
    clf = CalibratedClassifierCV(rf, method="sigmoid", cv=3).fit(X[train], res.loc[train, "seed_label"].to_numpy())
    p_rf = clf.predict_proba(X)[:, 1]

    Z = StandardScaler().fit_transform(np.hstack([U_loc, X_tab[:, -4:]]))
    gm = GaussianMixture(n_components=cfg.n_components, covariance_type="full",
                         random_state=cfg.seed, n_init=15, reg_covar=1e-5).fit(Z)
    cluster, proba = gm.predict(Z), gm.predict_proba(Z)
    res["cluster"] = cluster

    prof = (res.groupby("cluster")
              .agg(n_locations=("location_id", "count"),
                   pos_seed_rate=("seed_label", lambda s: (s == 1).mean()),
                   neg_seed_rate=("seed_label", lambda s: (s == 0).mean()),
                   n_days=("n_days", "mean"), longest_streak=("longest_streak", "mean"),
                   night_ratio_mean=("night_ratio_mean", "mean"), sporadicity=("sporadicity", "mean"))
              .reset_index())

    prof["cluster_score"] = (2.5 * prof.pos_seed_rate - 1.5 * prof.neg_seed_rate + 0.25 * prof.n_days
                             + 0.25 * prof.longest_streak + 0.5 * prof.night_ratio_mean - 0.5 * prof.sporadicity)
    ind_cluster = int(prof.sort_values("cluster_score", ascending=False).iloc[0]["cluster"])
    p_gmm = proba[:, ind_cluster]

    penalty = np.where((res.n_days <= 2) & (res.day_span <= 4), cfg.short_penalty, 1.0)
    res["p_rf"], res["p_gmm"] = p_rf, p_gmm
    res["p_raw"] = cfg.alpha * p_rf + (1 - cfg.alpha) * p_gmm
    res["p"] = res["p_raw"] * penalty
    res["industrial"] = res["p"] >= cfg.tau

    diag = dict(ranks=ranks, n_features_rf=X.shape[1], nbr_used=nbr is not None,
                nbr_known=int((~np.isnan(nbr)).sum()) if nbr is not None else 0, n_locations=len(res), n_seed_industrial=int((res.seed_label == 1).sum()),
                n_seed_fire=int((res.seed_label == 0).sum()), industrial_cluster=ind_cluster,
                cluster_profile=prof, core_norm=float(np.linalg.norm(G)), U_loc=U_loc)

    cand = ((res.n_days >= 2) | (res.day_span >= 5)).to_numpy()
    diag["_Z_cand"], diag["_cluster_cand"] = Z[cand], cluster[cand]
    if silhouette:
        diag["silhouette_candidates"] = detector_silhouette(diag, cfg.n_components)

    return res, diag


def detector_silhouette(diag, n_components=3):
    Z, c = diag.pop("_Z_cand"), diag.pop("_cluster_cand")
    return float(silhouette_score(Z, c)) if len(Z) > n_components and len(np.unique(c)) > 1 else np.nan
