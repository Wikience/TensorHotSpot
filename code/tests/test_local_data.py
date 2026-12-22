# (c) A. Trunina, R.A. Rodriges Zalipynis
"""Checks that the local data in data/ reproduce the inputs of the paper."""
import pandas as pd

from firms_static import config
from firms_static.sentinel import roi_nbr

CFG = config.load()
PUB = CFG["paths"]["published"]


def test_firms_archive_covers_the_study_period():
    d = pd.read_csv(CFG["paths"]["firms_csv"], usecols=["acq_date"])
    assert len(d) == 347924
    assert d.acq_date.min() == "2026-08-01" and d.acq_date.max() == "2026-11-02"


def test_sentinel2_windows_give_the_published_roi_nbr():
    for tag in ("rois_nbr_30d", "rois_nbr_90d", "rois_14d"):
        pub = pd.read_csv(PUB / f"{tag}.csv")
        sample = pd.concat([pub[pub.n_scenes > 0].sample(25, random_state=0), pub[pub.n_scenes == 0].head(3)])
        new = roi_nbr(sample.drop(columns=["nbr", "n_scenes", "n_px"]), CFG["paths"]["sentinel2"] / tag)

        assert (new.n_scenes.to_numpy() == sample.n_scenes.to_numpy()).all()
        assert (new.n_px.to_numpy() == sample.n_px.to_numpy()).all()

        a, b = new.nbr.to_numpy(), sample.nbr.to_numpy()
        assert ((a == b) | (pd.isna(a) & pd.isna(b))).all()
