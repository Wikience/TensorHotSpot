# (c) A. Trunina, R.A. Rodriges Zalipynis
import json

import numpy as np
import pandas as pd

from firms_static import config
from firms_static.lists import METHOD_NAMES, method_points, references, top30, validation_table
from firms_static.validation import attach_nbr, cross_cover, precision_at_k, summary

cfg = config.load()
R, P, V = cfg["paths"]["results"], cfg["paths"], cfg["validation"]
_, _, region = config.detections(cfg)

ref = references(cfg, region)
gppd, fl = ref.attrs["gppd"], ref.attrs["flares"]
ref.to_csv(R / "references.csv", index=False)

refinfo = dict(gppd_combustion=len(gppd), gppd_by_country=gppd.ref_country.value_counts().to_dict(),
               gppd_by_fuel=gppd.ref_detail.value_counts().to_dict(), flare_rows=fl.attrs["n_rows"],
               flare_sites=len(fl), flare_by_country=fl.ref_country.value_counts().to_dict())

gall = pd.read_csv(P["gppd"], low_memory=False)
from shapely import contains_xy
gin = gall[contains_xy(region, gall.longitude.to_numpy(), gall.latitude.to_numpy())]
refinfo.update(gppd_all_in_region=len(gin), gppd_all_by_country=gin.country.value_counts().to_dict())

(R / "references.json").write_text(json.dumps(refinfo, indent=1, default=str))
print(refinfo)

methods = {name: method_points(name, R) for name in METHOD_NAMES}

roi_det = pd.read_csv(R / f"rois_nbr_{cfg['period']['days']}d_detections.csv")
roi_tab = pd.read_csv(R / f"rois_nbr_{cfg['period']['days']}d.csv")

rows, prec = [], []
site_tables = {}
for name, pts in methods.items():
    mm = validation_table(pts, ref, roi_det, roi_tab, V)
    mm.to_csv(R / f"validation_{name}.csv", index=False)

    st = mm.groupby("site").agg(lat=("lat", "mean"), lon=("lon", "mean"), n_loc=("lat", "size"),
                                matched=("matched", "any"), p=("p", "max")).reset_index()
    site_tables[name] = st

    s = summary(mm)
    s.update(method=name, n_sites=len(st), n_sites_matched=int(st.matched.sum()),
             site_match_rate=float(st.matched.mean()) if len(st) else np.nan,
             nbr_known=int(mm.nbr.notna().sum()), nbr_mean=float(mm.nbr.mean()), nbr_median=float(mm.nbr.median()),
             nbr_below_01=float((mm.nbr < 0.1).mean()), nbr_above_03=float((mm.nbr > 0.3).mean()))
    rows.append(s)

    if pts["p"].notna().any():
        pk = precision_at_k(mm, "p", tuple(V["ks"]))
        pk.insert(0, "method", name)
        prec.append(pk)

pd.DataFrame(rows).to_csv(R / "validation_summary.csv", index=False)
pd.concat(prec).to_csv(R / "validation_precision_at_k.csv", index=False)
print(pd.DataFrame(rows).to_string())
print(pd.concat(prec).to_string())

names = list(site_tables)
ov = []
for a in names:
    for b in names:
        if a != b:
            c = cross_cover(site_tables[a], site_tables[b], V["radius_km"])
            ov.append(dict(a=a, b=b, a_sites=len(c), covered_by_b=int(c.sum()), share=float(c.mean()) if len(c) else np.nan))

pd.DataFrame(ov).to_csv(R / "compare_overlap.csv", index=False)

for ours in ("detector_30d", "detector_90d"):
    for theirs in ("ma2024_archive", "ma2024_archive_scaled", "ma2024_window"):
        A, B = site_tables[ours], site_tables[theirs]
        a_in_b, b_in_a = cross_cover(A, B, V["radius_km"]), cross_cover(B, A, V["radius_km"])

        rec = dict(ours=ours, theirs=theirs, ours_sites=len(A), theirs_sites=len(B),
                   ours_also_theirs=int(a_in_b.sum()), theirs_also_ours=int(b_in_a.sum()),
                   only_ours=int((~a_in_b).sum()), only_theirs=int((~b_in_a).sum()),
                   only_ours_matched=int(A.matched[~a_in_b].sum()), only_theirs_matched=int(B.matched[~b_in_a].sum()),
                   both_matched_ours=int(A.matched[a_in_b].sum()))
        ov.append(rec)
        print(rec)

pd.DataFrame([o for o in ov if "ours" in o]).to_csv(R / "compare_detector_vs_ma2024.csv", index=False)

d30 = top30(pd.read_csv(R / "validation_detector_30d.csv"))
d30.to_csv(R / "top30.csv", index=False)
print(d30[["lat", "lon", "p", "n_days", "matched", "ref_type", "distance_km", "nearest_name", "site", "nbr"]].to_string())
print("tied at the top score:", int((pd.read_csv(R / "validation_detector_30d.csv").p == d30.p.max()).sum()))

allr = pd.read_csv(R / f"detector_{cfg['period']['days']}d.csv").rename(columns={"lat_r": "lat", "lon_r": "lon"})
allr = attach_nbr(allr, roi_det, roi_tab)

nb = allr.groupby("industrial").nbr.describe()
nb["below_01"] = allr.groupby("industrial").nbr.apply(lambda x: (x < 0.1).mean())
nb["above_03"] = allr.groupby("industrial").nbr.apply(lambda x: (x > 0.3).mean())

nb.to_csv(R / "nbr_by_class.csv")
print(nb.to_string())
