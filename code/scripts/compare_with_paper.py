# (c) A. Trunina, R.A. Rodriges Zalipynis
"""Compare a fresh run with the outputs reported in the paper.

usage: python scripts/compare_with_paper.py [NEW_DIR [PAPER_DIR]]
  default NEW_DIR = code/output, PAPER_DIR = code/results (the frozen outputs of the paper)

Every file present in both folders is compared (CSV tables, JSON, GeoJSON, NumPy arrays, HTML);
output/lists/ and output/map/ are compared with lists/ and map/ at the repository root.
Timing fields are ignored. Numeric tolerances are rtol=1e-9 and atol=1e-12.
For a separate coordinate-only comparison of all source lists, run check_locations.py.
Exit status 1 if any compared file differs.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from firms_static import config

cfg = config.load()
new = Path(sys.argv[1]) if len(sys.argv) > 1 else cfg["paths"]["results"]
paper = Path(sys.argv[2]) if len(sys.argv) > 2 else cfg["paths"]["published"]
SKIP = {"timing.csv"}
TIME_COLS = {"seconds", "decomposition_s", "silhouette_s"}


def cmp_csv(a: Path, b: Path):
    x, y = pd.read_csv(a, low_memory=False), pd.read_csv(b, low_memory=False)
    x, y = x.drop(columns=[c for c in x.columns if c in TIME_COLS]), y.drop(columns=[c for c in y.columns if c in TIME_COLS])

    if list(x.columns) != list(y.columns):
        return "different columns"
    if len(x) != len(y):
        return f"different row count {len(x)} vs {len(y)}"

    worst = 0.0
    for c in x.columns:
        u, v = x[c], y[c]
        if u.dtype.kind in "fi" and v.dtype.kind in "fi":
            uu, vv = u.to_numpy(float), v.to_numpy(float)
            if not np.array_equal(np.isnan(uu), np.isnan(vv)):
                return f"column {c}: missing values differ"
            m = ~np.isnan(uu)
            if not np.allclose(uu[m], vv[m], rtol=1e-9, atol=1e-12):
                return f"column {c}: max difference {np.max(np.abs(uu[m] - vv[m])):.3g}"
            if m.any():
                worst = max(worst, float(np.max(np.abs(uu[m] - vv[m]))))
        elif not u.astype(str).equals(v.astype(str)):
            return f"column {c}: values differ"

    return "identical" if worst == 0 else f"equal (max difference {worst:.1e})"


def strip_times(o):
    if isinstance(o, dict):
        return {k: strip_times(v) for k, v in o.items() if not (k.endswith("_s") or k == "nbr_source")}
    if isinstance(o, list):
        return [strip_times(v) for v in o]

    return o


def close(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(close(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(close(u, v) for u, v in zip(a, b))
    if isinstance(a, float) or isinstance(b, float):
        try:
            return bool(np.isclose(float(a), float(b), rtol=1e-9, atol=1e-12, equal_nan=True))
        except (TypeError, ValueError):
            return False

    return a == b


def cmp_json(a: Path, b: Path):
    x, y = strip_times(json.loads(a.read_text())), strip_times(json.loads(b.read_text()))
    return "identical" if x == y else ("equal (floating-point)" if close(x, y) else "values differ")


def cmp_npy(a: Path, b: Path):
    x, y = np.load(a), np.load(b)
    if x.shape != y.shape:
        return "different shape"
    if np.array_equal(x, y):
        return "identical"

    d = float(np.max(np.abs(x - y)))
    return f"equal (max difference {d:.1e})" if np.allclose(x, y, rtol=1e-9, atol=1e-12) else f"max difference {d:.3g}"


def cmp_geojson(a: Path, b: Path):
    x, y = json.loads(a.read_text(encoding="utf-8")), json.loads(b.read_text(encoding="utf-8"))
    return "identical" if x == y else ("equal (floating-point)" if close(x, y) else "values differ")


def cmp_text(a: Path, b: Path):
    return "identical" if a.read_bytes() == b.read_bytes() else "content differs"


def compare(new_dir: Path, paper_dir: Path, label=""):
    bad = 0
    for f in sorted(new_dir.rglob("*")):
        rel = f.relative_to(new_dir)
        if not f.is_file() or rel.parts[0] in ("lists", "map") or f.name in SKIP or f.name.endswith("_timing.json"):
            continue

        g = paper_dir / rel
        if not g.exists():
            continue

        res = {".csv": cmp_csv, ".json": cmp_json, ".npy": cmp_npy, ".geojson": cmp_geojson,
               ".html": cmp_text}.get(f.suffix, lambda a, b: "not compared")(f, g)
        ok = res.startswith(("identical", "equal", "not compared"))
        bad += not ok
        print(f"{'OK  ' if ok else 'DIFF'} {label}{rel}: {res}")

    return bad


n = compare(new, paper)
if (new / "lists").is_dir():
    n += compare(new / "lists", cfg["paths"]["lists"], "lists/")
if (new / "map").is_dir():
    n += compare(new / "map", cfg["paths"]["map"], "map/")

print("all compared files agree with the paper" if n == 0 else f"{n} file(s) differ from the paper")
sys.exit(1 if n else 0)
