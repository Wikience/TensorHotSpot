# (c) A. Trunina, R.A. Rodriges Zalipynis
"""Compare all ten source lists by coordinates, preserving duplicate counts."""
import csv
import os
from collections import Counter
from decimal import Decimal
from pathlib import Path

CODE = Path(__file__).resolve().parent
reference = CODE.parent / "lists"
output = CODE / os.environ.get("TENSORHOTSPOT_RESULTS", "output") / "lists"


def locations(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return Counter((Decimal(r["lat"]), Decimal(r["lon"])) for r in csv.DictReader(stream))


expected = {p.relative_to(reference) for p in reference.glob("*/*.csv")}
actual = {p.relative_to(output) for p in output.glob("*/*.csv")}

if len(expected) != 10:
    raise SystemExit("Expected ten archived CSV lists")

failed = False
for name in sorted(expected | actual):
    if name not in expected or name not in actual:
        print("Unexpected" if name not in expected else "Missing", name)
        failed = True
        continue

    a, b = locations(reference / name), locations(output / name)
    failed |= a != b
    print(name, "missing:", (a - b).total(), "extra:", (b - a).total())

raise SystemExit(int(failed))
