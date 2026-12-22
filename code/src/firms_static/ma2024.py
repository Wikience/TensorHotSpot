# (c) A. Trunina, R.A. Rodriges Zalipynis
# Python implementation of the industrial heat source (IHS) identification method of
#   Ma C, Li T, Sui X, Liao R, Xie Y, Zhang P, Wu M, Wang D. Annual dynamics of global remote
#   industrial heat sources dataset from 2012 to 2021. Sci Data. 2024;11:631.
#   https://doi.org/10.1038/s41597-024-03461-3
# translated from the authors' MATLAB code: https://github.com/ccmch/industry (commit of 2 January 2024).
# Earlier description of the method: Ma C, et al. Sustainability. 2018;10(12):4419.
#   https://doi.org/10.3390/su10124419
# Correspondence with the MATLAB files:
#   _outliers, _drop_outliers  findOutlier.m
#   _isodata                   isodata_kmean_4.m
#   _rect_intersect            is_rect_intersect.m
#   _union                     union_cluster.m
#   build_objects, run_ma2024  firePoint2Object.m (detections -> objects; run order of exe.m)
#   object_features            getObjectFeaturesFun2.m (via getAllFeatures21.m / getAllFeatures22.m)
#   ihs_rule                   chinaHeavyIndustries_all.m (thresholds of the IHS rule)
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

R_EARTH_M = 6371000.0
MAX_BORDER_M = 800.0
MIN_POINTS_SPLIT = 10
UNION_MAX_M = 10000.0
INTERSECT_TH = 50
CLUSTER_NUM = 10000
MAX_NUM = 50000


def _gc_dist(lat1, lon1, lat2, lon2):
    p1, p2, dl = np.radians(lat1), np.radians(lat2), np.radians(lon2 - lon1)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * R_EARTH_M * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def _outliers(x):
    if len(x) < 2:
        return np.zeros(len(x), bool)

    return np.abs(x - x.mean()) > 3 * x.std(ddof=1)


def _drop_outliers(dd):
    dd = dd[~_outliers(dd[:, 0])]
    return dd[~_outliers(dd[:, 1])]


def _bbox(dd):
    lon0, lat0, lon1, lat1 = dd[:, 0].min(), dd[:, 1].min(), dd[:, 0].max(), dd[:, 1].max()
    return np.array([[lon0, lat0], [lon1, lat1]]), _gc_dist(lat0, lon0, lat0, lon1), _gc_dist(lat0, lon0, lat1, lon0)


class _Cluster:
    __slots__ = ("ori", "bb", "w", "h", "center")

    def __init__(self, ori, filtered, center):
        self.ori, self.center = ori, center
        self.bb, self.w, self.h = _bbox(filtered)


def _kmeans(xy, k, seed):
    km = KMeans(n_clusters=k, n_init=5, random_state=seed).fit(xy)
    return km.labels_, km.cluster_centers_


def _isodata(dd, C, rng):
    if len(dd) < C:
        C = min(2, len(dd))
    if C < 2:
        return [_Cluster(dd, dd, dd[:, :2].mean(0))]

    idx, ctrs = _kmeans(dd[:, :2], C, int(rng.integers(2**31)))
    out = []
    for j in range(C):
        part = dd[idx == j]
        if len(part) == 0:
            continue

        filt = _drop_outliers(part)
        c = _Cluster(part, filt, ctrs[j])
        if len(filt) > MIN_POINTS_SPLIT and max(c.w, c.h) > MAX_BORDER_M:
            out.extend(_isodata(part, 2, rng))
        else:
            out.append(c)

    return out


def _rect_intersect(A, B, th=INTERSECT_TH):
    zx = abs(A[0, 0] + A[1, 0] - B[0, 0] - B[1, 0]); x = abs(A[0, 0] - A[1, 0]) + abs(B[0, 0] - B[1, 0])
    zy = abs(A[0, 1] + A[1, 1] - B[0, 1] - B[1, 1]); y = abs(A[0, 1] - A[1, 1]) + abs(B[0, 1] - B[1, 1])
    if not (zx <= x and zy <= y):
        return False
    if th == 0:
        return True
    if (A[0, 0] - B[0, 0]) * (A[1, 0] - B[1, 0]) < 0 or (A[0, 1] - B[0, 1]) * (A[1, 1] - B[1, 1]) < 0:
        return True

    with np.errstate(divide="ignore", invalid="ignore"):
        ix = np.float64(x - zx) * 50 / min(abs(A[0, 0] - A[1, 0]), abs(B[0, 0] - B[1, 0]))
        iy = np.float64(y - zy) * 50 / min(abs(A[0, 1] - A[1, 1]), abs(B[0, 1] - B[1, 1]))
    m = np.fmax(ix, iy)
    return bool(m >= th)


def _union(clusters):
    while True:
        ctrs = np.array([c.center for c in clusters])
        alive = [True] * len(clusters)
        merged = 0

        for i in range(len(clusters)):
            if not alive[i]:
                continue
            ci = clusters[i]
            if max(ci.w, ci.h) >= UNION_MAX_M:
                continue
            near = np.argsort(np.hypot(ctrs[:, 0] - ctrs[i, 0], ctrs[:, 1] - ctrs[i, 1]), kind="stable")
            for j in near[1:min(3, len(near))]:
                if not alive[j] or not _rect_intersect(ci.bb, clusters[j].bb):
                    continue

                ori = np.vstack([ci.ori, clusters[j].ori])
                filt = _drop_outliers(ori)
                cand = _Cluster(ori, filt, filt[:, :2].mean(0))
                if max(cand.w, cand.h) < UNION_MAX_M:
                    clusters[i] = cand
                    alive[j] = False
                    merged += 1
                    break

        clusters = [c for c, a in zip(clusters, alive) if a]
        if not merged:
            return clusters


def build_objects(dd, rng):
    n = len(dd)
    if n < MAX_NUM:
        leaves = _isodata(dd, max(2, n // CLUSTER_NUM), rng)
    else:
        leaves = []
        n_full = n // MAX_NUM
        for i in range(n_full):
            leaves += _isodata(dd[i * MAX_NUM:(i + 1) * MAX_NUM], 10, rng)
        rest = dd[n_full * MAX_NUM:]
        if len(rest):
            leaves += _isodata(rest, max(2, (n - n_full * MAX_NUM) // CLUSTER_NUM), rng)

    return _union(leaves)


def object_features(ori):
    dd = ori[np.argsort(ori[:, 3], kind="stable")]
    dd = _drop_outliers(dd)
    day = dd[:, 3]
    gaps = np.diff(day)

    bb, w, h = _bbox(dd)
    area = w * h

    n, nd = len(dd), int((gaps > 0).sum()) + 1
    span = float(day.max() - day.min())

    if (gaps > 250).any():
        cuts = np.r_[0, np.where(gaps > 250)[0] + 1, len(day)]
        span1 = max(day[b - 1] - day[a] for a, b in zip(cuts[:-1], cuts[1:]))
    else:
        span1 = span

    return dict(lon=float(dd[:, 0].mean()), lat=float(dd[:, 1].mean()),
                min_lon=bb[0, 0], min_lat=bb[0, 1], max_lon=bb[1, 0], max_lat=bb[1, 1],
                width_m=w, height_m=h, points_num=n, points_num_d=nd, date_diff=span, date_diff1=span1,
                density=n * 1e6 / area if area > 0 else 0.0, density_d=nd * 1e6 / area if area > 0 else 0.0,
                frp_mean=float(dd[:, 2].mean()), first_day=float(day.min()), last_day=float(day.max()))


def ihs_rule(f: pd.DataFrame, time_diff, points_th=30, density_th=100, date_diff_th=90, date_diff1_th=30):
    with np.errstate(divide="ignore"):
        pct = time_diff / f.date_diff.to_numpy()
    pct = pct * np.cos(np.radians(35)) / np.cos(np.radians((f.min_lat + f.max_lat).to_numpy() / 2))

    nd, n = f.points_num_d, f.points_num
    return ((n * pct > points_th) & (f.density * pct > density_th) & (f.date_diff > date_diff_th)
            & (f.date_diff1 > date_diff1_th) & (n >= 9) & (f.density > 50) & (nd >= 5) & (f.density_d > 30)
            & ((nd >= 10) | ((nd < 10) & (nd / n > 0.8))))


def run_ma2024(det: pd.DataFrame, start: str, seed: int = 0, tile_deg: float = 1.0, max_tile_points: int = 100000):
    t0 = pd.Timestamp(start)
    day = (pd.to_datetime(det["acq_date"]) - t0).dt.days.to_numpy(dtype=float)
    dd_all = np.column_stack([det["longitude"].to_numpy(), det["latitude"].to_numpy(), det["frp"].to_numpy(), day])
    tx = np.floor(dd_all[:, 0] / tile_deg).astype(int); ty = np.floor(dd_all[:, 1] / tile_deg).astype(int)

    rng = np.random.default_rng(seed)
    rows = []

    for (a, b), idx in pd.Series(np.arange(len(dd_all))).groupby([tx, ty]).groups.items():
        tile = dd_all[np.asarray(idx)]
        subsets = [tile]
        if len(tile) > max_tile_points:
            mx, my = (a + 0.5) * tile_deg, (b + 0.5) * tile_deg
            q = (tile[:, 0] >= mx).astype(int) * 2 + (tile[:, 1] >= my).astype(int)
            subsets = [tile[q == k] for k in range(4) if (q == k).any()]

        for sub in subsets:
            sub = sub[np.argsort(sub[:, 3], kind="stable")]
            for obj in build_objects(sub, rng):
                rows.append(object_features(obj.ori))

    return pd.DataFrame(rows)
