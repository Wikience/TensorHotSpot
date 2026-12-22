# (c) A. Trunina, R.A. Rodriges Zalipynis
import numpy as np
import pandas as pd

from firms_static import features as F
from firms_static import ma2024, tucker as T
from firms_static.data import haversine_km, preprocess
from firms_static.validation import precision_at_k


def test_hooi_recovers_exact_low_rank_tensor():
    rng = np.random.default_rng(1)
    G = rng.standard_normal((3, 2, 2))
    Us = [np.linalg.qr(rng.standard_normal((n, r)))[0] for n, r in ((40, 3), (12, 2), (5, 2))]
    X = T.contract(G, Us)

    core, fac = T.hooi(X, (3, 2, 2), 3)

    assert T.relative_error(X, core, fac) < 1e-8
    assert T.compression_ratio(X.shape, (3, 2, 2)) == 40 * 12 * 5 / (12 + 120 + 24 + 10)


def test_hooi_is_deterministic():
    X = np.random.default_rng(2).random((30, 10, 4)) * (np.random.default_rng(3).random((30, 10, 4)) > 0.8)
    a = T.hooi(X, (4, 3, 2), 2)[1]
    b = T.hooi(T.TensorCOO.from_dense(X), (4, 3, 2), 2)[1]
    assert all(np.array_equal(x, y) for x, y in zip(a, b))


def test_rolling_mean_matches_pandas():
    d = pd.DataFrame(dict(latitude=[1.0] * 4, longitude=[2.0] * 4, frp=[1.0, 3.0, 5.0, 2.0],
                          acq_date=["2026-01-01", "2026-01-02", "2026-01-04", "2026-01-05"], daynight="N"))

    daily, locs, dates = F.daily_table(d)
    X = F.extended_tensor(daily, len(locs), len(dates))

    ref = pd.Series(X[0, :, 0]).rolling(3, min_periods=1).mean().to_numpy()
    assert np.allclose(X[0, :, 7], ref)


def test_preprocess_filters_and_deduplicates():
    d = pd.DataFrame(dict(latitude=[1, 1, 1, 2], longitude=[1, 1, 1, 2], frp=[1, 1, 0, 2], confidence=["n", "n", "h", "l"],
                          acq_date="2026-01-01", acq_time=[100, 100, 200, 300], daynight="N"))
    assert len(preprocess(d)) == 1


def test_haversine_one_degree_of_latitude():
    assert abs(haversine_km(0, 0, 1, 0) - 111.195) < 0.01


def test_precision_at_k_averages_ties():
    m = pd.DataFrame(dict(p=[0.9, 0.8, 0.8, 0.8], matched=[True, True, False, False], ref_type=["flare", "flare", None, None]))
    r = precision_at_k(m, ks=(2,))
    assert abs(r.precision_at_k[0] - (1 + 1 / 3) / 2) < 1e-12


def test_ma2024_single_compact_source_passes_published_rule():
    rng = np.random.default_rng(0)
    days = np.arange(0, 200, 2).astype(float)
    lon = -100.5 + rng.normal(0, 0.001, len(days)); lat = 35.5 + rng.normal(0, 0.001, len(days))
    det = pd.DataFrame(dict(longitude=lon, latitude=lat, frp=5.0,
                            acq_date=(pd.Timestamp("2026-01-01") + pd.to_timedelta(days, "D")).strftime("%Y-%m-%d")))

    obj = ma2024.run_ma2024(det, "2026-01-01")

    assert len(obj) == 1
    assert bool(ma2024.ihs_rule(obj, time_diff=200).iloc[0])


def test_rect_intersect_matlab_semantics():
    a = np.array([[0.0, 0.0], [1.0, 1.0]]); b = np.array([[0.5, 0.5], [2.0, 2.0]]); c = np.array([[3.0, 3.0], [4.0, 4.0]])
    assert ma2024._rect_intersect(a, b) and not ma2024._rect_intersect(a, c)
