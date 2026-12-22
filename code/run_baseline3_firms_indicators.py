# (c) A. Trunina, R.A. Rodriges Zalipynis
"""FIRMS detection type and STA layer for the paper's fixed top-30 locations.

usage: python run_baseline3_firms_indicators.py
The saved top30.csv fixes the reviewed sample because many top scores are tied. The FIRMS
archive and STA responses are read from data/firms/point_checks/.
Output: code/output/lists/Baseline3_FIRMS_indicators/, compared with the list of the paper.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from firms_static.runner import finish, step

step("08_firms_static_check.py")
sys.exit(finish("Baseline3_FIRMS_indicators"))
