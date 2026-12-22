# TensorHotSpot

**Stationary Heat Source Detector based on Satellite Data and Tensor Decompositions**

A. Trunina and R.A. Rodriges Zalipynis

[Interactive map](https://wikience.github.io/TensorHotSpot/) · [GeoJSON map](map/stationary_sources_map.geojson) · [Source lists](lists/README.md) · [Input data](#data-sources) · [Verification](#verification)

This repository reproduces the North America experiment using NASA FIRMS VIIRS
S-NPP detections and Sentinel-2 L2A imagery. The main 30-day window ends on
November 1, 2026. TensorHotSpot identifies **566 candidate locations grouped into
365 sites**. Of these, 189 sites are within 5 km of a reference object. A database
match is not an independently verified industrial label.

## Quick start

From the repository root, create a Python environment and run the detector:

```sh
cd code
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run_tensorhotspot.py
```

Use Python 3.13 for the original environment (Debian 13, Python 3.13.5).
On Windows, activate with `.venv\Scripts\activate`. After installation, the analysis
requires no network access or credentials. The 14-, 30- and 90-day NBR calculations use
local B8A/B12 pixels from `data/sentinel2/`.

## Results and commands

Run each command from `code/`. New files go to `code/output/`, including
`lists/<method>/` and `map/`. Archived results in [code/results](code/results/)
and [lists](lists/) are the comparison targets. Use a fresh output directory for
a clean rerun; the 30- and 90-day NBR steps otherwise reuse their previous output.

| Experiment | Command | Archived locations or records |
|---|---|---:|
| [TensorHotSpot](lists/TensorHotSpot/) · 30 d / 90 d / 30 d without NBR | `python run_tensorhotspot.py` | 566 / 4,635 / 581 |
| [1 · GPPD](lists/Baseline1_GPPD/) | `python run_baseline1_gppd.py` | 4,240 |
| [2 · World Bank](lists/Baseline2_WorldBank_flares/) | `python run_baseline2_flares.py` | 13,571 |
| [3 · FIRMS indicators](lists/Baseline3_FIRMS_indicators/) | `python run_baseline3_firms_indicators.py` | 30 fixed locations |
| [4 · Random Forest](lists/Baseline4_RandomForest/) | `python run_baseline4_random_forest.py` | 544 |
| [5 · Ma et al.](lists/Baseline5_Ma2024/) · 93 d / scaled 93 d / scaled 30 d | `python run_baseline5_ma2024.py` | 79 / 427 / 73 |
| All methods, Tucker experiments, validation and map | `python run_all.py` | 10 lists |

The FIRMS indicator analysis uses the [original sample](code/results/top30.csv)
because local archive responses exist only for those coordinates. It does not
independently detect new sources. The freshly ranked top 30 are kept separately.

## Maps

Open the [GeoJSON preview](map/stationary_sources_map.geojson) directly on GitHub.
The full interactive map with layer controls and score filters
([map/stationary_sources_map.html](map/stationary_sources_map.html), identical to
`docs/index.html`) is published with GitHub Pages at
<https://wikience.github.io/TensorHotSpot/>; it can also be opened locally in a browser. The HTML viewer uses external
Leaflet and Esri assets. Map rendering is not needed for analysis.

## Workflow

1. **Regions of interest and NBR** (`scripts/06_dbscan_rois_nbr.py`). FIRMS detections of the
   last 30 days (and of 90 days for the 90-day variant) are clustered with DBSCAN
   ($\varepsilon = 2$ km); for each region of interest (ROI) the mean NBR is computed from the stored
   Sentinel-2 windows in `data/sentinel2/rois_nbr_30d/` (`rois_nbr_90d/`).
2. **TensorHotSpot and baselines 4-5** (`scripts/03_run_methods.py`): the tensor of daily
   location dynamics, HOOI, weak labels, calibrated Random Forest and GMM (Eq 10 of the paper);
   the Random Forest baseline; the Python implementation of Ma et al.
3. **Validation** (`scripts/05_validate_methods.py`, or `04_validate_compare.py` for all methods
   with the summaries of the paper): each location is matched with the reference databases
   within 5 km, NBR of its ROI is attached, and locations closer than 5 km are grouped into sites.
4. **FIRMS-indicator check** (`scripts/08_firms_static_check.py`): FIRMS detection type and STA
   layer around the 30 locations fixed in `code/results/top30.csv`, from
   `data/firms/point_checks/`. This is a fixed-sample check, not an independent source detector.
5. **Lists and map** (`scripts/09_source_lists.py`, `scripts/10_map.py`).
6. **Comparison with the paper** (`scripts/compare_with_paper.py`).

`run_all.py` also runs the Tucker experiments (`scripts/02_tucker_experiments.py`: Table of
HOSVD vs HOOI, rank and window sweeps behind Figs 3-4), the validation summaries,
precision@k and method overlaps (`scripts/04_validate_compare.py`), and the NBR of the 14-day
ROIs shown in Fig 1.

## Verification

From `code/`, run `python -m pytest`. After a full run, use
`python check_locations.py` to compare coordinate multisets, including duplicates.
This check is separate from the strict file comparison run by each entry point.

The strict check returns a nonzero status on differences. Inspect the reported
files before using a rerun. In a macOS arm64 test with Python 3.14, the ten
location lists agreed, but calibrated RF probabilities differed by up to 0.003.
The top-30 membership changed by one location. Tie-adjusted database-match
precision@10 was 0.640625 versus 0.646154 in the archived run. Some nearest
reference names also differed.

### The 90-day NBR feature

The 90-day TensorHotSpot variant uses NBR of 8,039 ROIs computed from 104,019 Sentinel-2
windows stored in `data/sentinel2/rois_nbr_90d/` (about 10 GB). `run_tensorhotspot.py`
computes this NBR from the local windows (about one minute); the result equals the table of
the paper `code/results/rois_nbr_90d.csv` exactly.

To check all 90-day windows against that table offline, run from `code/`:

    python restore_sentinel90.py

The report goes to `code/output/verification.csv`. The option `--download` re-reads
missing windows from Microsoft Planetary Computer (`python -m pip install -r
requirements-restore.txt`); it is not needed when the repository is complete. See
[data/sentinel2/README.md](data/sentinel2/README.md#90-day-window).

## The method of Ma et al.

`code/src/firms_static/ma2024.py` is our Python implementation of the industrial heat source
identification of Ma et al. (2024), translated from the authors' MATLAB code
(https://github.com/ccmch/industry). The file header cites the paper and the MATLAB repository
and maps each Python function to the MATLAB file it was translated from.

> Ma C, Li T, Sui X, Liao R, Xie Y, Zhang P, Wu M, Wang D. Annual dynamics of global remote
> industrial heat sources dataset from 2012 to 2021. Sci Data. 2024;11:631.
> https://doi.org/10.1038/s41597-024-03461-3

## Data sources

| Folder | Source | Terms |
|---|---|---|
| `data/firms/` | NASA FIRMS, VIIRS S-NPP 375 m active fires (NRT, standard processing, STA layer) | [copyright.txt](data/firms/copyright.txt) |
| `data/sentinel2/` | Copernicus Sentinel-2 L2A via Microsoft Planetary Computer | [copyright.txt](data/sentinel2/copyright.txt) |
| `data/references/` | WRI Global Power Plant Database; World Bank Global Flaring and Methane Reduction Partnership; Natural Earth | [copyright.txt](data/references/copyright.txt) |

## Copyright

(c) A. Trunina, R.A. Rodriges Zalipynis

Source datasets are subject to their providers' terms (see the copyright.txt file in each
data folder).
