# Source lists

Stationary heat sources found by TensorHotSpot and by each baseline in the North America
experiment of the paper (VIIRS S-NPP NRT detections, windows ending November 1, 2026). Every
list is given as CSV and as GeoJSON (the GeoJSON opens as a map in GitHub's file viewer).
The files are written by `code/scripts/09_source_lists.py --published` from `code/results/`;
`code/run_*.py` recompute them from the data (see the main README).

| Folder | File | Method | Rows |
|---|---|---|---|
| `TensorHotSpot/` | `tensorhotspot_30d` | TensorHotSpot, 30 days (October 3 - November 1), main result | 566 |
| | `tensorhotspot_90d` | TensorHotSpot, 90 days (August 4 - November 1) | 4,635 |
| | `tensorhotspot_noNBR_30d` | TensorHotSpot without the NBR feature (ablation), 30 days | 581 |
| `Baseline1_GPPD/` | `gppd_power_plants` | Global Power Plant Database: combustion and nuclear plants in the study region | 4,240 |
| `Baseline2_WorldBank_flares/` | `worldbank_flare_sites` | World Bank flare sites in the study region (2012-2025, unique coordinates) | 13,571 |
| `Baseline3_FIRMS_indicators/` | `firms_indicators_top30` | FIRMS detection type and STA layer at the 30 highest-scoring TensorHotSpot locations | 30 |
| `Baseline4_RandomForest/` | `random_forest_30d` | Random Forest on aggregate features: industrial in both 30-day periods | 544 |
| `Baseline5_Ma2024/` | `ma2024_archive_93d` | Ma et al., 93-day archive (August 1 - November 1), published thresholds | 79 |
| | `ma2024_archive_93d_scaled` | Ma et al., 93-day archive, duration thresholds $\times T/365$ | 427 |
| | `ma2024_window_30d` | Ma et al., 30-day window, duration thresholds $\times T/365$ | 73 |

Rows are locations. The paper counts sites: locations of one method closer than 5 km form one
site (column `site`), so the number of sites in the paper is smaller than the number of rows.

## Columns

TensorHotSpot, Random Forest and Ma et al.:

| Column | Meaning |
|---|---|
| `lat`, `lon` | location, degrees: detection coordinates rounded to $0.01^\circ$ (TensorHotSpot, Random Forest) or mean coordinates of the detections of the object (Ma et al.) |
| `p` | TensorHotSpot: fused score p (Eq 10); Random Forest: probability of the industrial class in the first period; empty for Ma et al. |
| `p_rf`, `p_gmm` | TensorHotSpot: calibrated Random Forest and GMM components of p |
| `n_days`, `day_span` | TensorHotSpot: days with detections; days between the first and last detection, inclusive |
| `frp_sum_mean`, `night_ratio_mean` | TensorHotSpot: mean daily sum of FRP (MW); mean fraction of nighttime detections |
| `points_num`, `points_num_d`, `date_diff` | Ma et al.: detections and days with detections of the object; days between its first and last detection |
| `width_m`, `height_m` | Ma et al.: bounding box of the object, m |
| `distance_km` | distance to the nearest object of the two reference databases (haversine, km) |
| `nearest_type`, `nearest_name` | type (`power_plant` or `flare`) and name of that object (flares have no names) |
| `matched` | `True` if the nearest reference object is within 5 km |
| `ref_type` | type of the matched reference object, empty if not matched |
| `roi_cluster`, `nbr` | 30-day DBSCAN region of interest of the location (`cluster` in `code/results/rois_nbr_30d.csv`, for every list) and its mean Sentinel-2 NBR; `roi_cluster` is `-1` and `nbr` is empty if the location is farther than 1 km from any clustered detection of the 30-day window; `nbr` is also empty if the ROI has no valid Sentinel-2 pixels |
| `site` | site id: DBSCAN with $\varepsilon = 5$ km over the locations of this list |

Baselines 1 and 2: `lat`, `lon`, `ref_type`, `ref_name`, `ref_country` and `ref_detail`
(primary fuel for power plants).

Baseline 3: `lat`, `lon`, `p`, `matched`, `ref_type`, `distance_km` of the TensorHotSpot
location; for each period (`2025`: January-December 2025, `2026`: January-July 2026) the
number of standard-processing VIIRS S-NPP detections within 1.5 km (`n_`), their counts by
FIRMS detection type (`type0_` vegetation fire, `type1_` volcano, `type2_` other static land
source, `type3_` water), the share of type 2 (`share_type2_`), days with detections (`days_`)
and the first detection date (`first_`); `sta_n` is the number of STA-layer detections within
1.5 km from August 1 to November 1, 2026.
