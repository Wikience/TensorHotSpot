# (c) A. Trunina, R.A. Rodriges Zalipynis
"""Verify the stored 90-day Sentinel-2 windows offline, or re-read missing ones.

By default the windows in data/sentinel2/rois_nbr_90d/ are checked against the NBR table of
the paper (code/results/rois_nbr_90d.csv) without network access. Only --download contacts
Microsoft Planetary Computer, to fetch windows missing from the folder. Never called by the
detector.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

CODE = Path(__file__).resolve().parent
sys.path.insert(0, str(CODE / "src"))
from firms_static.sentinel import roi_nbr

TABLE = CODE / "results/rois_nbr_90d.csv"
DATA = CODE.parent / "data/sentinel2"
REPORTS = CODE / "output"
TAG = "rois_nbr_90d"
PERIOD = "2026-08-04T00:00:00Z/2026-11-01T23:59:59Z"


def recover(cat, row, path):
    import planetary_computer as pc
    import rasterio
    from rasterio.windows import Window, from_bounds
    from rasterio.warp import transform_bounds

    bounds = [row[k] for k in ("west", "south", "east", "north")]
    items = list(cat.search(collections=["sentinel-2-l2a"], bbox=bounds,
                            datetime=PERIOD, query={"eo:cloud_cover": {"lt": 10}},
                            max_items=100).items())

    if len(items) != row["n_scenes"]:
        raise ValueError(f"catalog returned {len(items)} vs {row['n_scenes']} expected")

    roi = {k: row[k] for k in ("cluster", "west", "south", "east", "north")}
    roi.update(n_items=len(items), period=PERIOD, max_cloud=10)
    meta = dict(roi=roi, items=[])
    arrays = {}

    for i, item in enumerate(items):
        info = dict(order=i, item_id=item.id, datetime=item.datetime.isoformat(),
                    processing_baseline=item.properties["s2:processing_baseline"],
                    cloud_cover=item.properties["eo:cloud_cover"],
                    mgrs_tile=item.properties.get("s2:mgrs_tile"), status="read_failed")
        meta["items"].append(info)

        shape = None
        pair = {}
        for band in ("B8A", "B12"):
            key = band.lower()
            href = item.assets[band].href
            info[key + "_href"] = href.split("?")[0]

            with rasterio.open(pc.sign(href)) as ds:
                w = from_bounds(*transform_bounds("EPSG:4326", ds.crs, *bounds),
                                transform=ds.transform).round_offsets().round_lengths()
                extent = Window(0, 0, ds.width, ds.height)
                if not rasterio.windows.intersect(w, extent):
                    break
                w = w.intersection(extent)
                info[key + "_window"] = list(w.flatten())

                if shape is None:
                    factor = max(1, int(np.ceil(max(w.width, w.height) / 256)))
                    shape = tuple(max(1, int(x // factor)) for x in (w.height, w.width))
                    info.update(shape=shape, crs=str(ds.crs),
                                b8a_window_transform=list(ds.window_transform(w)))
                pair[f"{key}_{i:03d}"] = ds.read(1, window=w, out_shape=shape,
                                                 resampling=rasterio.enums.Resampling.nearest)
        else:
            arrays.update(pair)
            info["status"] = "ok"

    temp = path.with_suffix(".partial.npz")
    np.savez_compressed(temp, meta=json.dumps(meta), **arrays)
    temp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=DATA,
                        help="Folder that holds rois_nbr_90d/ (default: data/sentinel2)")
    parser.add_argument("--download", action="store_true", help="Fetch missing ROI files")
    parser.add_argument("--limit", type=int, help="Check only the first N ROIs")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("Use a positive limit")

    root = args.folder.resolve()
    folder = root / TAG
    reports = REPORTS if root.is_relative_to(CODE.parent) else root
    reports.mkdir(parents=True, exist_ok=True)
    folder.mkdir(parents=True, exist_ok=True)

    table = pd.read_csv(TABLE)
    if len(table) != 8039 or table.cluster.nunique() != 8039 or table.n_scenes.sum() != 104019:
        sys.exit("Unexpected reference table")
    if args.limit:
        table = table.head(args.limit)
    paths = [folder / f"roi_{k:05d}.npz" for k in table.cluster]

    from concurrent.futures import ThreadPoolExecutor
    from threading import local
    from time import sleep

    state = local()

    def fetch(pair):
        row, path = pair
        if path.exists():
            return
        if not args.download:
            raise FileNotFoundError(f"Missing {path}; use --download")
        for attempt in range(3):
            try:
                if not hasattr(state, "cat"):
                    import pystac_client
                    state.cat = pystac_client.Client.open(
                        "https://planetarycomputer.microsoft.com/api/stac/v1", timeout=30)
                recover(state.cat, row, path)
                return
            except Exception as exc:
                if attempt == 2:
                    return f"{path.name}: {type(exc).__name__}"
                sleep(3 * (attempt + 1))

    failures = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i, error in enumerate(pool.map(fetch, zip(table.to_dict("records"), paths)), 1):
            if error:
                failures.append(error)
                print(error, flush=True)
            if i % 100 == 0:
                print(f"{i}/{len(paths)} processed; {len(failures)} failed", flush=True)
    if failures:
        (reports / "failed.txt").write_text("\n".join(failures) + "\n")
        sys.exit(f"Incomplete recovery; see {reports / 'failed.txt'} and rerun to resume.")

    actual = roi_nbr(table.drop(columns=["nbr", "n_px", "n_scenes"]), folder)
    bad = ((actual.n_px != table.n_px) | (actual.n_scenes != table.n_scenes) |
           ~np.isclose(actual.nbr, table.nbr, atol=1e-12, rtol=0, equal_nan=True))
    actual.assign(mismatch=bad).to_csv(reports / "verification.csv", index=False)
    if bad.any():
        sys.exit(f"{bad.sum()} mismatched ROIs; inspect {reports / 'verification.csv'}.")
    print("Verified ROIs:", len(paths))


if __name__ == "__main__":
    main()
