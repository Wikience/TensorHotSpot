# (c) A. Trunina, R.A. Rodriges Zalipynis
"""FIRMS stationarity indicators for the 30 locations fixed in the paper.

For each location: VIIRS S-NPP standard-processing (SP) archive detections within 1.5 km in
2025 and January-July 2026 with their detection type, and FIRMS Static Thermal Anomalies (STA)
detections in August-November 2026. The FIRMS responses are read from data/firms/point_checks/
(one CSV per location, layer and period, as returned by the FIRMS API); nothing is downloaded.
"""
import io
import sys
from datetime import date, timedelta

import pandas as pd

from firms_static import config
from firms_static.data import haversine_km

cfg = config.load()
R = cfg["paths"]["results"]
raw = cfg["paths"]["firms_point_checks"]

RADIUS_KM = 1.5
PERIODS = {"2025": (date(2025, 1, 1), date(2025, 12, 31)), "2026": (date(2026, 1, 1), date(2026, 7, 31))}


def query(layer, a, b, lat, lon):
    out, d = [], a
    while d <= b:
        e = min(b, d + timedelta(days=89))
        f = raw / f"{layer}_{lat:.2f}_{lon:.2f}_{d}_{e}.csv"
        if not f.exists():
            sys.exit(f"Missing local FIRMS response {f}")
        txt = f.read_text()
        if txt.count("\n") >= 1 and len(txt.splitlines()) > 1:
            out.append(pd.read_csv(io.StringIO(txt)))
        d = e + timedelta(days=1)

    if not out:
        return pd.DataFrame()
    df = pd.concat(out, ignore_index=True)
    df["latitude"], df["longitude"] = df.latitude.astype(float), df.longitude.astype(float)
    return df


top = pd.read_csv(cfg["paths"]["published"] / "top30.csv")
pts = top.drop_duplicates(subset=["lat", "lon"])

rows = []
for p in pts.itertuples():
    rec = dict(lat=p.lat, lon=p.lon, p=p.p, matched=p.matched, ref_type=p.ref_type, distance_km=p.distance_km)

    for tag, (a, b) in PERIODS.items():
        sp = query("VIIRS_SNPP_SP", a, b, p.lat, p.lon)
        if len(sp):
            sp = sp[haversine_km(p.lat, p.lon, sp.latitude, sp.longitude) <= RADIUS_KM]

        tc = sp["type"].value_counts() if len(sp) else pd.Series(dtype=int)
        n = len(sp)
        rec.update({f"n_{tag}": n, f"type0_{tag}": int(tc.get(0, 0)), f"type2_{tag}": int(tc.get(2, 0)),
                    f"type3_{tag}": int(tc.get(3, 0)), f"type1_{tag}": int(tc.get(1, 0)),
                    f"share_type2_{tag}": round(tc.get(2, 0) / n, 3) if n else None,
                    f"days_{tag}": int(sp.acquire_time.str[:10].nunique()) if n else 0,
                    f"first_{tag}": sp.acquire_time.min()[:10] if n else ""})

    sta = query("STA", date(2026, 8, 1), date(2026, 11, 1), p.lat, p.lon)
    if len(sta):
        sta = sta[haversine_km(p.lat, p.lon, sta.latitude, sta.longitude) <= RADIUS_KM]
    rec["sta_n"] = len(sta)
    rows.append(rec)
    print(rec, flush=True)

pd.DataFrame(rows).to_csv(R / "firms_static_check.csv", index=False)
