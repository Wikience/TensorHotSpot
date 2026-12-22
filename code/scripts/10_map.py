# (c) A. Trunina, R.A. Rodriges Zalipynis
"""Map of the stationary heat sources found by TensorHotSpot and the baselines.

usage: python scripts/10_map.py [--published]
  default      map of the fresh run in code/output/ -> code/output/map/
  --published  map of the paper outputs in code/results/ -> map/ and docs/ at the repository root

Writes two files:
  stationary_sources_map.geojson  rendered as an interactive map by GitHub's file viewer
  stationary_sources_map.html     stand-alone Leaflet page with layer switches and filters; open
                                  it in a browser (it loads Leaflet and base-map tiles online)
With --published, the HTML page is also written to docs/index.html (with docs/.nojekyll), the
site that GitHub Pages serves from the main branch, /docs folder.
"""
import json
import sys

import pandas as pd

from firms_static import config
from firms_static.validation import cross_cover

cfg = config.load()
published = "--published" in sys.argv
R = cfg["paths"]["published"] if published else cfg["paths"]["results"]
out = cfg["paths"]["map"] if published else cfg["paths"]["results"] / "map"
out.mkdir(parents=True, exist_ok=True)


def rnd(x, n=3):
    return None if pd.isna(x) else round(float(x), n)


def name(x):
    return None if pd.isna(x) else str(x)


ma = pd.read_csv(R / "validation_ma2024_archive.csv")
layers = {}
for key in ("detector_30d", "detector_90d"):
    v = pd.read_csv(R / f"validation_{key}.csv")
    also = cross_cover(v, ma, cfg["validation"]["radius_km"])
    layers[key] = [dict(lat=r.lat, lon=r.lon, p=rnd(r.p), prf=rnd(r.p_rf), pg=rnd(r.p_gmm), nd=int(r.n_days),
                        span=int(r.day_span), frp=rnd(r.frp_sum_mean, 2), night=rnd(r.night_ratio_mean, 2),
                        m=bool(r.matched), rt=r.nearest_type, rn=name(r.nearest_name), d=rnd(r.distance_km, 2),
                        ma=bool(a), nbr=rnd(r.nbr, 2))
                   for r, a in zip(v.itertuples(), also)]

rf = pd.read_csv(R / "validation_rf_baseline.csv")
layers["rf"] = [dict(lat=r.lat, lon=r.lon, p=rnd(r.p), m=bool(r.matched), rt=r.nearest_type, rn=name(r.nearest_name),
                     d=rnd(r.distance_km, 2), nbr=rnd(r.nbr, 2)) for r in rf.itertuples()]

layers["ma"] = [dict(lat=r.lat, lon=r.lon, n=int(r.points_num), nd=int(r.points_num_d), span=int(r.date_diff),
                     w=int(r.width_m), h=int(r.height_m), m=bool(r.matched), rt=r.nearest_type, rn=name(r.nearest_name),
                     d=rnd(r.distance_km, 2), nbr=rnd(r.nbr, 2))
                for r in ma.itertuples()]

ref = pd.read_csv(R / "references.csv")
layers["gppd"] = [dict(lat=r.lat, lon=r.lon, n=str(r.ref_name), f=str(r.ref_detail)) for r in ref[ref.ref_type == "power_plant"].itertuples()]
layers["flare"] = [dict(lat=round(r.lat, 4), lon=round(r.lon, 4)) for r in ref[ref.ref_type == "flare"].itertuples()]

# GeoJSON: the three method layers of Figs 5-7 (TensorHotSpot 30 days, Random Forest, Ma et al. 93 days).
GJ = [("detector_30d", "TensorHotSpot, 30 days", "#6c3483"), ("rf", "Random Forest (baseline 4)", "#e67e22"),
      ("ma", "Ma et al. (baseline 5), 93 days", "#2e86c1")]

feats = []
for key, title, color in GJ:
    for p in layers[key]:
        props = {"method": title, "marker-color": color, "marker-size": "small",
                 "lat": round(p["lat"], 5), "lon": round(p["lon"], 5)}

        if "p" in p:
            props["score_p"] = p["p"]
        if key == "detector_30d":
            props.update(active_days=p["nd"], span_days=p["span"], mean_daily_frp_mw=p["frp"], night_ratio=p["night"],
                         found_by_ma2024=p["ma"])
        if key == "ma":
            props.update(detections=p["n"], detection_days=p["nd"], span_days=p["span"], object_m=f"{p['w']} x {p['h']}")

        props.update(roi_nbr=p["nbr"], in_reference_db=p["m"], nearest_reference=p["rt"],
                     nearest_reference_name=p.get("rn"), nearest_reference_km=p["d"])

        feats.append({"type": "Feature", "properties": props,
                      "geometry": {"type": "Point", "coordinates": [round(p["lon"], 5), round(p["lat"], 5)]}})

gj = {"type": "FeatureCollection", "name": "Stationary heat sources, North America, VIIRS S-NPP NRT, 30 days to 1 Nov 2026",
      "features": feats}
(out / "stationary_sources_map.geojson").write_text(json.dumps(gj, ensure_ascii=False, indent=0), encoding="utf-8")

HTML = r"""<!-- (c) A. Trunina, R.A. Rodriges Zalipynis -->
<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Stationary heat sources</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
:root{--bg:#f7f7f5;--panel:#ffffff;--text:#1d1d1f;--muted:#6b6b70;--line:#e2e2e0;--accent:#6C3483}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#17171a;--panel:#222226;--text:#ececef;--muted:#a0a0a8;--line:#36363c;--accent:#b784d6}}
html,body{margin:0;height:100%;background:var(--bg);color:var(--text);font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif}
#wrap{display:flex;height:100%}
#side{width:320px;flex:none;overflow:auto;background:var(--panel);border-right:1px solid var(--line);padding:16px;box-sizing:border-box}
#map{flex:1}
h1{font-size:17px;margin:0 0 4px}
.sub{color:var(--muted);font-size:12.5px;margin-bottom:14px}
.row{display:flex;align-items:center;gap:8px;margin:7px 0}
.sw{width:12px;height:12px;border-radius:50%;flex:none;border:1px solid rgba(0,0,0,.25)}
.cnt{margin-left:auto;color:var(--muted);font-variant-numeric:tabular-nums}
fieldset{border:1px solid var(--line);border-radius:8px;margin:12px 0;padding:8px 10px}
legend{color:var(--muted);font-size:12px;padding:0 4px}
input[type=range]{width:100%}
.note{color:var(--muted);font-size:12px;margin-top:14px}
.leaflet-popup-content{font-size:12.5px;line-height:1.4}
.leaflet-popup-content td{padding:0 6px 0 0;vertical-align:top}
@media (max-width:720px){#wrap{flex-direction:column}#side{width:100%;height:auto;max-height:42%;border-right:0;border-bottom:1px solid var(--line)}}
</style></head><body><div id="wrap">
<div id="side">
<h1>Stationary heat sources</h1>
<div class="sub">North America, VIIRS S-NPP NRT. Primary window: 30 days ending __END__.</div>
<fieldset><legend>Methods</legend>
<label class="row"><input type="checkbox" data-l="detector_30d" checked><span class="sw" style="background:#6C3483"></span>TensorHotSpot, 30 days<span class="cnt" id="c_detector_30d"></span></label>
<label class="row"><input type="checkbox" data-l="detector_90d"><span class="sw" style="background:#C39BD3"></span>TensorHotSpot, 90 days<span class="cnt" id="c_detector_90d"></span></label>
<label class="row"><input type="checkbox" data-l="ma"><span class="sw" style="background:#2E86C1"></span>Ma et al. (2024), 93 days, published thresholds<span class="cnt" id="c_ma"></span></label>
<label class="row"><input type="checkbox" data-l="rf"><span class="sw" style="background:#E67E22"></span>Random Forest (baseline 4)<span class="cnt" id="c_rf"></span></label>
</fieldset>
<fieldset><legend>Reference databases</legend>
<label class="row"><input type="checkbox" data-l="gppd"><span class="sw" style="background:#17202A"></span>GPPD power plants<span class="cnt" id="c_gppd"></span></label>
<label class="row"><input type="checkbox" data-l="flare"><span class="sw" style="background:#F1C40F"></span>World Bank flares<span class="cnt" id="c_flare"></span></label>
</fieldset>
<fieldset><legend>TensorHotSpot filter</legend>
<div class="row">p &ge; <b id="pv">0.60</b></div>
<input type="range" id="pmin" min="0.6" max="1" step="0.01" value="0.6">
<label class="row"><input type="checkbox" id="unm">only locations not in the databases</label>
<label class="row"><input type="checkbox" id="noma">only locations not found by Ma et al.</label>
</fieldset>
<div class="note">A location matches a database if a reference object lies within 5 km. ROI NBR is the mean Sentinel-2 normalized burn ratio over the DBSCAN region of interest of the location (30 days). Click a point for its features and a link to satellite imagery. Base maps: Esri World Light Gray Canvas and Esri World Imagery.</div>
</div><div id="map"></div></div>
<script>
const D=__DATA__;
const map=L.map('map',{preferCanvas:true,worldCopyJump:true}).setView([40,-100],4);
const esri='https://server.arcgisonline.com/ArcGIS/rest/services/';
const osm=L.layerGroup([L.tileLayer(esri+'Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}',{maxNativeZoom:16,maxZoom:19,attribution:'Tiles &copy; Esri, HERE, Garmin, &copy; OpenStreetMap contributors'}),
  L.tileLayer(esri+'Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}',{maxNativeZoom:16,maxZoom:19})]).addTo(map);
const sat=L.tileLayer(esri+'World_Imagery/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Tiles &copy; Esri, Maxar, Earthstar Geographics'});
L.control.layers({'Map (Esri Light Gray)':osm,'Satellite (Esri World Imagery)':sat},{},{position:'topright'}).addTo(map);
const R=L.canvas({padding:.5});
const TYPE={power_plant:'power plant',flare:'flare'};
const g=(lat,lon)=>`<a href="https://www.google.com/maps/@${lat},${lon},1500m/data=!3m1!1e3" target="_blank" rel="noopener">satellite view</a>`;
const nb=p=>p.nbr===null||p.nbr===undefined?'not computed':p.nbr;
const ref=p=>p.m?`yes, ${TYPE[p.rt]||p.rt}, ${p.d} km`:`no (nearest object ${p.d} km)`;
function pop(k,p){
 const c=`${p.lat.toFixed(2)}, ${p.lon.toFixed(2)}`;
 if(k.startsWith('detector'))return `<b>TensorHotSpot</b> ${c}<table><tr><td>p</td><td>${p.p} (RF ${p.prf}, GMM ${p.pg})</td></tr><tr><td>active days</td><td>${p.nd} of ${p.span}</td></tr><tr><td>daily FRP</td><td>${p.frp} MW</td></tr><tr><td>night fraction</td><td>${p.night}</td></tr><tr><td>ROI NBR</td><td>${nb(p)}</td></tr><tr><td>in databases</td><td>${ref(p)}${p.rn&&p.m?'<br>'+p.rn:''}</td></tr><tr><td>Ma et al.</td><td>${p.ma?'also found':'not found'}</td></tr></table>${g(p.lat,p.lon)}`;
 if(k==='ma')return `<b>Ma et al. (2024)</b> ${c}<table><tr><td>detections</td><td>${p.n}, days ${p.nd}, span ${p.span}</td></tr><tr><td>object</td><td>${p.w} &times; ${p.h} m</td></tr><tr><td>ROI NBR</td><td>${nb(p)}</td></tr><tr><td>in databases</td><td>${ref(p)}</td></tr></table>${g(p.lat,p.lon)}`;
 if(k==='rf')return `<b>Random Forest</b> ${c}<br>p = ${p.p}<br>ROI NBR: ${nb(p)}<br>in databases: ${ref(p)}<br>${g(p.lat,p.lon)}`;
 if(k==='gppd')return `<b>${p.n}</b><br>GPPD, ${p.f}<br>${g(p.lat,p.lon)}`;
 return `<b>Flare</b> ${c}<br>${g(p.lat,p.lon)}`;
}
const STYLE={detector_30d:'#6C3483',detector_90d:'#C39BD3',ma:'#2E86C1',rf:'#E67E22',gppd:'#17202A',flare:'#F1C40F'};
const groups={};
function build(k){
 const pmin=+document.getElementById('pmin').value, unm=document.getElementById('unm').checked, noma=document.getElementById('noma').checked;
 if(groups[k])map.removeLayer(groups[k]);
 const gr=L.layerGroup(); let n=0;
 for(const p of D[k]){
  if(k.startsWith('detector')&&(p.p<pmin||(unm&&p.m)||(noma&&p.ma)))continue;
  const rad=k.startsWith('detector')?Math.max(3,Math.min(9,2+8*(p.p-0.5))):(k==='flare'?2.5:4);
  L.circleMarker([p.lat,p.lon],{renderer:R,radius:rad,color:k==='flare'?'#9A7D0A':'#fff',weight:k==='flare'?0.5:1,fillColor:STYLE[k],fillOpacity:.85}).bindPopup(()=>pop(k,p)).addTo(gr); n++;
 }
 groups[k]=gr; document.getElementById('c_'+k).textContent=n;
 if(document.querySelector(`[data-l="${k}"]`).checked)gr.addTo(map);
}
Object.keys(D).forEach(build);
document.querySelectorAll('[data-l]').forEach(cb=>cb.addEventListener('change',()=>{const k=cb.dataset.l;cb.checked?groups[k].addTo(map):map.removeLayer(groups[k]);}));
const rebuild=()=>{document.getElementById('pv').textContent=(+document.getElementById('pmin').value).toFixed(2);build('detector_30d');build('detector_90d');};
['pmin','unm','noma'].forEach(id=>document.getElementById(id).addEventListener('input',rebuild));
</script></body></html>"""

html = HTML.replace("__DATA__", json.dumps(layers, ensure_ascii=False, separators=(",", ":"))).replace("__END__", "November 1, 2026")
(out / "stationary_sources_map.html").write_text(html, encoding="utf-8")

if published:
    docs = out.parent / "docs"
    docs.mkdir(exist_ok=True)
    (docs / "index.html").write_text(html, encoding="utf-8")
    (docs / ".nojekyll").write_text("", encoding="utf-8")

print("wrote", out, {k: len(v) for k, v in layers.items()}, "GeoJSON features:", len(feats))
