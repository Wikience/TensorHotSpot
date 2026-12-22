# (c) A. Trunina, R.A. Rodriges Zalipynis
"""Baseline 2: flare sites of the World Bank gas flaring data in the study region.

usage: python run_baseline2_flares.py
Output: code/output/lists/Baseline2_WorldBank_flares/, compared with the list of the paper.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from firms_static.runner import finish, step

step("05_validate_methods.py")
sys.exit(finish("Baseline2_WorldBank_flares"))
