# (c) A. Trunina, R.A. Rodriges Zalipynis
"""DBSCAN regions of interest (ROIs) of FIRMS detections and their mean Sentinel-2 NBR.

usage: python scripts/06_dbscan_rois_nbr.py 30 --feature   # NBR feature of the detector, 30 days
       python scripts/06_dbscan_rois_nbr.py 90 --feature   # NBR feature of the detector, 90 days
       python scripts/06_dbscan_rois_nbr.py 14             # ROIs of Fig 1 (14 days)

The B8A/B12 windows are read from data/sentinel2/<tag>/ (no network access).
"""
import json
import sys
import time

from firms_static import config
from firms_static.data import window
from firms_static.sentinel import dbscan_rois, roi_nbr

cfg = config.load()
R, c = cfg["paths"]["results"], cfg["dbscan_rois"]
_, det, _ = config.detections(cfg)

feature = "--feature" in sys.argv
args = [a for a in sys.argv[1:] if not a.startswith("--")]
n_days = int(args[0]) if args else c["days"]
if feature:
    c = cfg["nbr_feature"]

tag = f"rois_nbr_{n_days}d" if feature else f"rois_{n_days}d"
windows = cfg["paths"]["sentinel2"] / tag
if not windows.is_dir():
    sys.exit(f"No local Sentinel-2 windows for {tag} in {windows} (see data/sentinel2/README.md).")

d = window(det, cfg["period"]["end"], n_days)
start, end = d.acq_date.min(), d.acq_date.max()

t0 = time.perf_counter()
d, rois = dbscan_rois(d, c["eps_km"], c["min_samples"], c["buffer_km"], c["max_side_km"])
t_db = time.perf_counter() - t0
print(start, end, "detections", len(d), "clusters", len(rois), "noise", int((d.cluster < 0).sum()), "capped", int(rois.capped.sum()), flush=True)

t0 = time.perf_counter()
rois = roi_nbr(rois, windows, log=lambda m: print(m, flush=True))
t_nbr = time.perf_counter() - t0

rois.to_csv(R / f"{tag}.csv", index=False)
d.to_csv(R / f"{tag}_detections.csv", index=False)
(R / f"{tag}_timing.json").write_text(json.dumps(dict(days=n_days, eps_km=c["eps_km"], start=start, end=end, n_det=len(d),
    n_rois=len(rois), n_nbr=int(rois.nbr.notna().sum()), dbscan_s=round(t_db, 2), nbr_s=round(t_nbr, 2),
    nbr_source="local Sentinel-2 windows"), indent=1))

print("NBR computed for", int(rois.nbr.notna().sum()), "of", len(rois), f"{t_nbr:.0f}s")
