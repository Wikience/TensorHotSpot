# (c) A. Trunina, R.A. Rodriges Zalipynis
"""The whole North America experiment of the paper from the local data (about 25 minutes, 4 cores).

usage: python run_all.py
Steps: NBR of the 30-day and 14-day ROIs from local Sentinel-2 windows; Tucker experiments
(Table of HOSVD/HOOI, rank and window sweeps); TensorHotSpot and baselines 4-5; validation,
precision@k and comparisons; baseline 3; all source lists; the map. Every output in
code/output/ is then compared with the outputs of the paper in code/results/.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from firms_static.runner import nbr_30d, nbr_90d, results, step

nbr_30d()
step("06_dbscan_rois_nbr.py", "14")
nbr_90d()

step("02_tucker_experiments.py")
step("03_run_methods.py")
step("04_validate_compare.py")

step("08_firms_static_check.py")
step("09_source_lists.py")
step("10_map.py")

print(f"\nSource lists: {results() / 'lists'}\nMap: {results() / 'map'}", flush=True)
sys.exit(step("compare_with_paper.py", check=False))
