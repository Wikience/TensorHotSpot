# Map of stationary heat sources

North America, VIIRS S-NPP NRT detections, primary 30-day window ending November 1, 2026.

| File | How to view |
|---|---|
| [stationary_sources_map.geojson](stationary_sources_map.geojson) | Opens as an interactive map directly in GitHub's file viewer: TensorHotSpot (30 days, 566 locations), Random Forest (baseline 4, 544) and Ma et al. (baseline 5, 93 days, 79). Click a marker to see its attributes. |
| [stationary_sources_map.html](stationary_sources_map.html) | Full interactive map with layer switches (also TensorHotSpot 90 days and both reference databases), a score filter and satellite basemap. GitHub shows this file as source code; view it at **<https://wikience.github.io/TensorHotSpot/>** (GitHub Pages, served from [`docs/index.html`](../docs/index.html), an identical copy) or open it locally in a browser. |

## GeoJSON attributes

| Attribute | Meaning |
|---|---|
| `method` | layer: TensorHotSpot (30 days), Random Forest (baseline 4) or Ma et al. (baseline 5, 93 days, published thresholds) |
| `lat`, `lon` | location, degrees (see [lists/README.md](../lists/README.md#columns)) |
| `score_p` | TensorHotSpot: fused score p; Random Forest: probability of the industrial class (`p` of the lists) |
| `active_days`, `span_days` | TensorHotSpot: days with detections; days between the first and last detection, inclusive (`n_days`, `day_span`) |
| `mean_daily_frp_mw`, `night_ratio` | TensorHotSpot: mean daily sum of FRP, MW; mean fraction of nighttime detections (`frp_sum_mean`, `night_ratio_mean`) |
| `found_by_ma2024` | TensorHotSpot: an object of Ma et al. (93 days) lies within 5 km |
| `detections`, `detection_days`, `span_days`, `object_m` | Ma et al.: `points_num`, `points_num_d` and `date_diff` (whole days) of the lists; `object_m` is the text `"<width_m> x <height_m>"` in whole meters |
| `roi_nbr` | mean Sentinel-2 NBR of the 30-day ROI of the location (`nbr`) |
| `in_reference_db` | the nearest reference object is within 5 km (`matched`) |
| `nearest_reference`, `nearest_reference_name`, `nearest_reference_km` | type, name and distance of the nearest reference object (`nearest_type`, `nearest_name`, `distance_km`) |
| `marker-color`, `marker-size` | marker style for GitHub's map viewer |

Values are rounded: scores to 3 decimals, FRP, night ratio, NBR and distance to 2.

Both files and `docs/index.html` are written by `code/scripts/10_map.py --published` from
`code/results/`. The HTML page loads Leaflet and Esri base-map tiles from the internet;
the analysis itself does not need them.
