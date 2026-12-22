# (c) A. Trunina, R.A. Rodriges Zalipynis
import time

import numpy as np
import pandas as pd

from firms_static import config, features as F, tucker as T
from firms_static.data import window
from firms_static.detector import latent_separation_score

cfg = config.load()
_, det, _ = config.detections(cfg)
end, tx = cfg["period"]["end"], cfg["tucker_experiments"]
rows = []


def experiment(days, ranks, iters, tag):
    w = window(det, end, days)
    daily, locs, dates = F.daily_table(w, cfg["detector"]["spatial_eps_deg"])
    Xn = T.normalize_tensor(F.basic_tensor(daily, len(locs), len(dates)))

    t0 = time.perf_counter()
    G_s, U_s = T.hosvd(Xn, ranks)
    t_hosvd = time.perf_counter() - t0

    U_o = U_s
    for _ in range(iters):
        U_o = T.hooi_sweep(Xn, U_o)
    G_o = T.core(Xn, U_o)
    t_hooi = time.perf_counter() - t0

    for method, G, Us, t in (("HOSVD", G_s, U_s, t_hosvd), ("HOOI", G_o, U_o, t_hooi)):
        t1 = time.perf_counter()
        sil = latent_separation_score(Us[0])
        rows.append(dict(tag=tag, days=days, start=w.acq_date.min(), end=w.acq_date.max(), n_det=len(w),
                         n_loc=len(locs), n_time=len(dates), rank=str(tuple(ranks)), method=method,
                         hooi_iters=iters if method == "HOOI" else 0,
                         rel_error=T.relative_error(Xn, G, Us), cr=T.compression_ratio(Xn.shape, ranks),
                         silhouette=sil, decomposition_s=t, silhouette_s=time.perf_counter() - t1))
        print(rows[-1], flush=True)


experiment(cfg["period"]["days"], tuple(tx["ranks_table"]), tx["hooi_iters_table"], "table")
for r in tx["rank_grid"]:
    experiment(cfg["period"]["days"], tuple(r), tx["hooi_iters_grid"], "rank")
for d in cfg["period"]["windows"]:
    experiment(d, tuple(tx["ranks_table"]), tx["hooi_iters_window"], "window")

out = cfg["paths"]["results"] / "tucker_experiments.csv"
pd.DataFrame(rows).to_csv(out, index=False)
print("wrote", out)
