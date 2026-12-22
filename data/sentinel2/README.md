# Sentinel-2 data

Bands B8A and B12 of the Copernicus Sentinel-2 Level-2A products that were read for the
regions of interest (ROIs) of the paper, stored so that the NBR of every ROI can be recomputed
without network access (`code/src/firms_static/sentinel.py`, function `roi_nbr`).

| Folder | ROIs | Windows | Period | Used for |
|---|---|---|---|---|
| `rois_nbr_30d/` | 3,161 | 17,587 | October 3 - November 1, 2026 | NBR feature of TensorHotSpot (30 days); NBR columns of all lists |
| `rois_nbr_90d/` | 8,039 | 104,019 | August 4 - November 1, 2026 | NBR feature of TensorHotSpot (90 days) |
| `rois_14d/` | 1,939 | 4,579 | October 19 - November 1, 2026 | Fig 1 |

A window is the part of one Sentinel-2 product (one item of the catalog) inside one ROI.

## How the windows were selected and read

The ROIs are DBSCAN clusters of FIRMS detections ($\varepsilon = 2$ km, 3 detections, 2 km buffer, at most
50 km per side; `firms_static.sentinel.dbscan_rois`). For each ROI the SpatioTemporal Asset
Catalog of Microsoft Planetary Computer (`https://planetarycomputer.microsoft.com/api/stac/v1`)
was queried with

* collection `sentinel-2-l2a`, bounding box = ROI, datetime = the period above,
* `eo:cloud_cover < 10`, at most 100 items, in the order returned by the catalog.

For every item, the ROI bounds were transformed to the product's CRS and rounded to whole
pixels of B8A (20 m), clipped to the product, and read from the Cloud Optimized GeoTIFF. If the
window is longer than 256 pixels along a side, it was read at reduced resolution (nearest
neighbor, from the raster overviews) so that each side has at most 256 pixels. B12 was read to
the same shape as B8A. The stored arrays are exactly these reads: digital numbers of the L2A
product, before the offset of 1000 that `roi_nbr` subtracts for processing baseline 04.00 or later.

## Files

`<folder>/roi_<cluster>.npz`, one per ROI (NumPy archive, deflate-compressed):

* `meta`: a JSON string with two entries.
  `roi`: `cluster`, `west`, `south`, `east`, `north` (degrees), `max_cloud` (cloud limit, %),
  `n_items` and the period: `start` and `end` in `rois_nbr_30d/` and `rois_14d/`, `period` in
  `rois_nbr_90d/`.
  `items`, one entry per catalog item: `order`, `item_id`, `datetime`, `cloud_cover`,
  `processing_baseline`, `mgrs_tile`, asset URLs (`b8a_href`, `b12_href`), `crs`, pixel windows
  (`b8a_window`, `b12_window`: column offset, row offset, width, height),
  `b8a_window_transform` (affine transform of the window: 6 coefficients, 9 in
  `rois_nbr_90d/`), output shape (`out_height`, `out_width`; in `rois_nbr_90d/` `shape` =
  height, width) and `status` (`ok` or `read_failed`); in `rois_nbr_30d/` and `rois_14d/` also
  `error` (the read error of a `read_failed` item, otherwise empty). Window fields are absent for
  items whose window lies outside the product raster;
* `b8a_<k>`, `b12_<k>`: uint16 arrays of item `k` (`k` = `order`).

`rois_nbr_30d/scenes.csv` and `rois_14d/scenes.csv` list the same metadata, one row per ROI
and item; for `rois_nbr_90d/` the metadata is only inside each NPZ.

```python
from firms_static.sentinel import load_roi_windows
meta, bands = load_roi_windows("data/sentinel2/rois_nbr_30d/roi_00001.npz")
```

## Provenance and checks

The windows were read again on December 14, 2026, with the same catalog query and the same
window arithmetic as the run of the paper in November 2026. For every ROI, the NBR, the number of
catalog items (`n_scenes`) and the number of valid pixels (`n_px`) recomputed from the stored
files equal the values of the paper (`code/results/rois_nbr_30d.csv`, `code/results/rois_14d.csv`)
exactly; `code/tests/test_local_data.py` repeats this check on a sample.

Some items have `status` `read_failed` (27 for the 30-day ROIs, 5 for the 14-day ROIs): the
catalog footprint of the product intersects the ROI, but the ROI window lies outside the
product raster. As in the paper, such items count in `n_scenes` but contribute no pixels.

## 90-day window

The windows of the 90-day ROIs were read again on December 21-22, 2026, by
`code/restore_sentinel90.py --download` with the query above for the period of the 90-day
variant and the ROI bounds of `code/results/rois_nbr_90d.csv`. For all 8,039 ROIs the NBR,
`n_scenes` and `n_px` recomputed from the stored files equal the values of the paper exactly
(`python restore_sentinel90.py` from `code/` repeats this check offline). 102 items have
`status` `read_failed`, as explained above. The scene IDs of the original 90-day run were not
kept, so this agreement does not prove pixel-level identity with that run.

Terms of use and attribution: [copyright.txt](copyright.txt).
