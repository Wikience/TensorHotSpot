# FIRMS data

## na_VIIRS_SNPP_NRT_2026-08-01_2026-11-02.csv

All VIIRS S-NPP 375 m near-real-time active-fire detections (product VNP14IMGTDL_NRT) that NASA
FIRMS delivered for the bounding box $180^\circ\mathrm{W}$ - $10^\circ\mathrm{W}$, $7^\circ\mathrm{N}$ - $84^\circ\mathrm{N}$ from August 1 to November 2, 2026:
347,924 rows. This is the complete download on which every analysis of the paper is based; the
code restricts it to the study region (North America, `firms_static.data.north_america_mask`)
and preprocesses it (Algorithm 1).

* Obtained on November 15, 2026 through the FIRMS Area API,
  `https://firms.modaps.eosdis.nasa.gov/api/area/csv/<MAP_KEY>/VIIRS_SNPP_NRT/-180,7,-10,84/<days>/<start>`,
  in successive requests of at most five days; the responses were concatenated, exact duplicate
  rows removed, and rows outside August 1 - November 2 dropped. Columns are as delivered by FIRMS.
* FIRMS stopped providing S-NPP NRT data on November 2, 2026; that day is incomplete, so all
  analysis windows end on November 1, 2026.

## point_checks/

FIRMS responses used by baseline 3 (`code/scripts/08_firms_static_check.py`) for the 30
highest-scoring TensorHotSpot locations, obtained on November 15, 2026 through the FIRMS API
`https://firms.modaps.eosdis.nasa.gov/api/identify/csv/<layer>/<satellite>/<from>..<to>/<lon>,<lat>,0.03/`
(detections within $0.03^\circ$ of the location, at most 90 days per request). One CSV per location,
layer and period, named `<layer>_<lat>_<lon>_<from>_<to>.csv`:

* `VIIRS_SNPP_SP_*`: VIIRS S-NPP standard-processing archive with the detection `type` field,
  January 1, 2025 - July 31, 2026 (the latest month available in standard processing at that time);
* `STA_*`: FIRMS Static Thermal Anomalies layer, August 1 - November 1, 2026.

The script keeps detections within 1.5 km of each location.

Terms of use and attribution: [copyright.txt](copyright.txt).
