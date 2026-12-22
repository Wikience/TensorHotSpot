# (c) A. Trunina, R.A. Rodriges Zalipynis
from __future__ import annotations

import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLISHED = ROOT / "results"


def load(path: str | Path = ROOT / "config" / "north_america_2026.toml") -> dict:
    cfg = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    work = Path(cfg["paths"]["work"]).expanduser()
    if not work.is_absolute():
        work = (ROOT / work).resolve()

    cfg["paths"] = {k: (work / v if k not in ("work", "results") else Path(v).expanduser()) for k, v in cfg["paths"].items()}
    cfg["paths"]["work"] = work

    res = Path(os.environ.get("TENSORHOTSPOT_RESULTS", cfg["paths"]["results"])).expanduser()
    cfg["paths"]["results"] = res if res.is_absolute() else ROOT / res
    cfg["paths"]["results"].mkdir(parents=True, exist_ok=True)
    cfg["paths"]["published"] = PUBLISHED

    return cfg


def detections(cfg: dict):
    from .data import load_firms, north_america_mask, preprocess

    region = north_america_mask(cfg["paths"]["countries"], cfg["firms"]["region_buffer_deg"], tuple(cfg["firms"]["bbox"]))
    raw = load_firms(cfg["paths"]["firms_csv"], region)
    return raw, preprocess(raw), region
