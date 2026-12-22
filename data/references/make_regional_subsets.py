# (c) A. Trunina, R.A. Rodriges Zalipynis
"""One-off preparation of the regional reference files in this folder (not part of the pipeline).

Keeps the rows of the original global files whose coordinates fall inside the study region
(North America buffered by 0.7 degrees, the same mask as firms_static.data.north_america_mask).
Field values of the Global Power Plant Database are copied as text, unchanged. The World Bank
flare table is the 'Dashboard_file' sheet of the original workbook, written as CSV.

usage: python make_regional_subsets.py <wri_global_power_plant_database.csv> \
           <worldbank_flare_locations_2012_2025.xlsx>
"""
import csv
import sys
from pathlib import Path

import pandas as pd
from shapely import contains_xy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "code" / "src"))
from firms_static.data import north_america_mask

gppd_src, flares_src = Path(sys.argv[1]), Path(sys.argv[2])
region = north_america_mask(HERE / "ne_50m_admin_0_countries.geojson", 0.7, (-180.0, 7.0, -10.0, 84.0))

g = pd.read_csv(gppd_src, low_memory=False)
keep = contains_xy(region, g.longitude.to_numpy(), g.latitude.to_numpy())

with open(gppd_src, newline="", encoding="utf-8") as fi:
    rows = list(csv.reader(fi))
assert len(rows) == len(g) + 1

with open(HERE / "gppd_north_america.csv", "w", newline="", encoding="utf-8") as fo:
    w = csv.writer(fo, lineterminator="\n")
    w.writerow(rows[0])
    w.writerows(r for r, k in zip(rows[1:], keep) if k)

print("GPPD:", len(g), "rows ->", int(keep.sum()))

f = pd.read_excel(flares_src, sheet_name="Dashboard_file")
ok = f["lat"].notna() & f["lon"].notna()
keep = ok.to_numpy() & contains_xy(region, f["lon"].to_numpy(dtype=float), f["lat"].to_numpy(dtype=float))

f[keep].to_csv(HERE / "worldbank_flares_north_america.csv", index=False)
print("Flares:", len(f), "rows ->", int(keep.sum()))
