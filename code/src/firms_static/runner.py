# (c) A. Trunina, R.A. Rodriges Zalipynis
"""Helpers for the run_*.py entry points: run pipeline steps and prepare their inputs."""
from __future__ import annotations

import os
import subprocess
import sys

from . import config

CODE = config.ROOT


def step(script: str, *args: str, check: bool = True) -> int:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([str(CODE / "src")] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))

    print(f"\n$ python scripts/{script} {' '.join(args)}".rstrip(), flush=True)
    return subprocess.run([sys.executable, str(CODE / "scripts" / script), *args], cwd=CODE, env=env, check=check).returncode


def results():
    return config.load()["paths"]["results"]


def nbr_30d():
    """NBR of the 30-day ROIs from the local Sentinel-2 windows (computed once per output folder)."""
    if not (results() / "rois_nbr_30d.csv").exists():
        step("06_dbscan_rois_nbr.py", "30", "--feature")


def nbr_90d():
    """NBR of the 90-day ROIs from the local Sentinel-2 windows (computed once per output folder)."""
    if not (results() / "rois_nbr_90d.csv").exists():
        step("06_dbscan_rois_nbr.py", "90", "--feature")


def finish(*folders: str) -> int:
    step("09_source_lists.py", *folders)
    print(f"\nSource lists: {results() / 'lists'}", flush=True)
    return step("compare_with_paper.py", check=False)
