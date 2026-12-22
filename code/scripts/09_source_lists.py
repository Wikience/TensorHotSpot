# (c) A. Trunina, R.A. Rodriges Zalipynis
"""Write the source lists of TensorHotSpot and of every baseline as CSV and GeoJSON.

usage: python scripts/09_source_lists.py [--published] [Folder ...]
  default      lists from the fresh run in code/output/ -> code/output/lists/
  --published  lists from the paper outputs in code/results/ -> lists/ at the repository root
  Folder       restrict to some folders, e.g. TensorHotSpot Baseline4_RandomForest
"""
import sys

from firms_static import config
from firms_static.lists import write_lists

cfg = config.load()

published = "--published" in sys.argv
folders = [a for a in sys.argv[1:] if not a.startswith("--")] or None
src = cfg["paths"]["published"] if published else cfg["paths"]["results"]
out = cfg["paths"]["lists"] if published else cfg["paths"]["results"] / "lists"

write_lists(src, out, folders)
print("lists written to", out)
