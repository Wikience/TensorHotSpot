# (c) A. Trunina, R.A. Rodriges Zalipynis
# Runs our Python implementation (src/firms_static/ma2024.py) of the method of
#   Ma C, Li T, Sui X, Liao R, Xie Y, Zhang P, Wu M, Wang D. Annual dynamics of global remote
#   industrial heat sources dataset from 2012 to 2021. Sci Data. 2024;11:631.
#   https://doi.org/10.1038/s41597-024-03461-3
# translated from the authors' MATLAB code: https://github.com/ccmch/industry
"""Baseline 5: the threshold method of Ma et al. (2024), Python port in src/firms_static/ma2024.py.

usage: python run_baseline5_ma2024.py
Three variants: 93-day archive with the published thresholds, the same archive with duration
thresholds scaled to its length, and the 30-day window with scaled thresholds.
Output: code/output/lists/Baseline5_Ma2024/, compared with the lists of the paper.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from firms_static.runner import finish, nbr_30d, step

nbr_30d()
step("03_run_methods.py", "ma2024")
step("05_validate_methods.py", "ma2024_archive", "ma2024_archive_scaled", "ma2024_window")

sys.exit(finish("Baseline5_Ma2024"))
