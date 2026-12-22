# (c) A. Trunina, R.A. Rodriges Zalipynis
"""TensorHotSpot source lists (30 and 90 days, and the 30-day ablation without NBR).

usage: python run_tensorhotspot.py
Output: code/output/lists/TensorHotSpot/, compared with lists/TensorHotSpot/ of the paper.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from firms_static.runner import finish, nbr_30d, nbr_90d, step

nbr_30d()
nbr_90d()
step("03_run_methods.py", "detector")
step("05_validate_methods.py", "detector_30d", "detector_90d", "detector_nonbr_30d")

sys.exit(finish("TensorHotSpot"))
