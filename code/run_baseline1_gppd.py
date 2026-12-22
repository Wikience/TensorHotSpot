# (c) A. Trunina, R.A. Rodriges Zalipynis
"""Baseline 1: power plants of the Global Power Plant Database in the study region.

usage: python run_baseline1_gppd.py
Output: code/output/lists/Baseline1_GPPD/, compared with lists/Baseline1_GPPD/ of the paper.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from firms_static.runner import finish, step

step("05_validate_methods.py")
sys.exit(finish("Baseline1_GPPD"))
