# (c) A. Trunina, R.A. Rodriges Zalipynis
"""Baseline 4: Random Forest on aggregate features (industrial in both 30-day periods).

usage: python run_baseline4_random_forest.py
Output: code/output/lists/Baseline4_RandomForest/, compared with the list of the paper.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from firms_static.runner import finish, nbr_30d, step

nbr_30d()
step("03_run_methods.py", "rf")
step("05_validate_methods.py", "rf_baseline")

sys.exit(finish("Baseline4_RandomForest"))
