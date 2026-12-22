# (c) A. Trunina, R.A. Rodriges Zalipynis
import json
import sys
import time

import numpy as np
import pandas as pd

from firms_static import config, features as F
from firms_static.data import window
from firms_static.detector import DetectorConfig, detector_silhouette, run_detector
from firms_static.ma2024 import ihs_rule, run_ma2024
from firms_static.rf_baseline import run_rf_baseline

cfg = config.load()
R = cfg["paths"]["results"]
_, det, _ = config.detections(cfg)
end, days = cfg["period"]["end"], cfg["period"]["days"]

which = [a.split("=")[0] for a in sys.argv[1:]] or ["detector", "rf", "ma2024"]
only_days = [int(a.split("=")[1]) for a in sys.argv[1:] if a.startswith("detector=")]
timing = []


def tick(method, stage, t0, **kw):
    timing.append(dict(method=method, stage=stage, seconds=round(time.perf_counter() - t0, 2), **kw))
    print(timing[-1], flush=True)


if "detector" in which:
    from firms_static.sentinel import location_nbr

    dc = cfg["detector"]
    dcfg = DetectorConfig(ranks=tuple(dc["ranks"]), hooi_iters=dc["hooi_iters"], n_components=dc["n_components"],
                          alpha=dc["alpha"], tau=dc["tau"], short_penalty=dc["short_penalty"], seed=dc["seed"])

    for d in only_days or sorted({days, max(cfg["period"]["windows"])}):
        w = window(det, end, d)
        t0 = time.perf_counter()
        daily, locs, dates = F.daily_table(w, dc["spatial_eps_deg"])
        X = F.extended_tensor(daily, len(locs), len(dates))
        summ = F.location_summary(daily, locs)
        tick("detector", "features", t0, days=d, n_det=len(w), n_loc=len(locs))

        rt = json.loads((R / f"rois_nbr_{d}d_timing.json").read_text())
        timing.append(dict(method="detector", stage="dbscan+sentinel2_nbr", seconds=round(rt["dbscan_s"] + rt["nbr_s"], 2),
                           days=d, n_det=rt["n_det"], n_loc=rt["n_rois"]))

        rd, rr = pd.read_csv(R / f"rois_nbr_{d}d_detections.csv"), pd.read_csv(R / f"rois_nbr_{d}d.csv")
        t0 = time.perf_counter()
        _, nbr = location_nbr(summ.lat_r.to_numpy(), summ.lon_r.to_numpy(), rd, rr)
        tick("detector", "attach_nbr", t0, days=d, n_det=len(w), n_loc=len(locs))

        for tag, extra in (("", nbr), ("_nonbr", None)):
            t0 = time.perf_counter()
            res, diag = run_detector(X, summ, dcfg, silhouette=False, nbr=extra)
            tick("detector" + tag, "model", t0, days=d, n_det=len(w), n_loc=len(locs))

            t0 = time.perf_counter()
            diag["silhouette_candidates"] = detector_silhouette(diag, dcfg.n_components)
            diag["silhouette_s"] = round(time.perf_counter() - t0, 2)

            if extra is None:
                res["nbr"] = nbr

            res.to_csv(R / f"detector{tag}_{d}d.csv", index=False)
            np.save(R / f"detector{tag}_{d}d_Uloc.npy", diag.pop("U_loc"))
            diag["cluster_profile"] = diag["cluster_profile"].to_dict("records")
            diag.update(start=w.acq_date.min(), end=w.acq_date.max(), n_industrial=int(res.industrial.sum()))
            (R / f"detector{tag}_{d}d_diag.json").write_text(json.dumps(diag, indent=1, default=str))
            print(d, tag or "with NBR", "industrial", int(res.industrial.sum()), "of", len(res), flush=True)

if "rf" in which:
    p1 = window(det, end, days)
    p2 = window(det, cfg["period"]["rf_period2_end"], days)

    t0 = time.perf_counter()
    both, ts1, diag = run_rf_baseline(p1, p2)
    tick("rf", "features+model", t0, days=days, n_det=len(p1) + len(p2), n_loc=diag["n_loc_p1"] + diag["n_loc_p2"])

    both.to_csv(R / "rf_baseline.csv", index=False)
    ts1.to_csv(R / "rf_baseline_p1_all.csv", index=False)
    diag.update(p1=[p1.acq_date.min(), p1.acq_date.max()], p2=[p2.acq_date.min(), p2.acq_date.max()])
    (R / "rf_baseline_diag.json").write_text(json.dumps(diag, indent=1, default=str))
    print(json.dumps(diag, indent=1, default=str), flush=True)

if "ma2024" in which:
    variants = [("archive", "archive", False), ("archive_scaled", "archive", True), ("window", "window", True)]
    objects = {}
    for tag, src, scaled in variants:
        if src not in objects:
            if src == "archive":
                w = det[(det.acq_date >= cfg["period"]["archive_start"]) & (det.acq_date <= end)]
            else:
                w = window(det, end, days)

            start = w.acq_date.min()
            t0 = time.perf_counter()
            obj = run_ma2024(w, start)
            n_days = (pd.Timestamp(end) - pd.Timestamp(start)).days + 1
            tick("ma2024", "objects+features", t0, days=n_days, n_det=len(w), n_obj=len(obj), run=src)
            objects[src] = (obj, start, n_days, len(w))

        obj, start, n_days, n_det = objects[src]
        obj = obj.copy()

        th = dict(date_diff_th=90 * n_days / 365, date_diff1_th=30 * n_days / 365) if scaled else dict(date_diff_th=90, date_diff1_th=30)
        t0 = time.perf_counter()
        obj["ihs"] = ihs_rule(obj, n_days - 1, **th)
        tick("ma2024", "rules", t0, days=n_days, n_det=n_det, n_obj=len(obj), run=tag)

        obj.to_csv(R / f"ma2024_{tag}.csv", index=False)
        (R / f"ma2024_{tag}_params.json").write_text(json.dumps(dict(start=start, end=end, time_diff=n_days - 1, **th), indent=1))
        print(tag, start, end, "objects", len(obj), "IHS", int(obj.ihs.sum()), th, flush=True)

tf = R / "timing.csv"
pd.DataFrame(timing).to_csv(tf, mode="a", header=not tf.exists(), index=False)
