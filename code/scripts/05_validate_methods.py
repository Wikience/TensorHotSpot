# (c) A. Trunina, R.A. Rodriges Zalipynis
"""Match the locations of selected methods with the reference databases (validation tables).

usage: python scripts/05_validate_methods.py [method ...]
  methods: detector_30d detector_nonbr_30d detector_90d rf_baseline
           ma2024_archive ma2024_archive_scaled ma2024_window
Always writes references.csv (baselines 1 and 2); writes top30.csv with detector_30d.
The same tables, with the summaries and comparisons of the paper, come from 04_validate_compare.py.
"""
import sys

import pandas as pd

from firms_static import config
from firms_static.lists import METHOD_NAMES, method_points, references, top30, validation_table

cfg = config.load()
R, V = cfg["paths"]["results"], cfg["validation"]

names = sys.argv[1:]
unknown = [n for n in names if n not in METHOD_NAMES]
if unknown:
    sys.exit(f"unknown method(s) {unknown}; choose from {METHOD_NAMES}")

_, _, region = config.detections(cfg)
ref = references(cfg, region)
ref.to_csv(R / "references.csv", index=False)
print("references:", (ref.ref_type == "power_plant").sum(), "power plants,", (ref.ref_type == "flare").sum(), "flare sites")

if names:
    roi_det = pd.read_csv(R / f"rois_nbr_{cfg['period']['days']}d_detections.csv")
    roi_tab = pd.read_csv(R / f"rois_nbr_{cfg['period']['days']}d.csv")

for name in names:
    mm = validation_table(method_points(name, R), ref, roi_det, roi_tab, V)
    mm.to_csv(R / f"validation_{name}.csv", index=False)
    print(f"{name}: {len(mm)} locations, {int(mm.matched.sum())} in the databases, {mm.site.nunique()} sites")
    if name == "detector_30d":
        top30(mm).to_csv(R / "top30.csv", index=False)
