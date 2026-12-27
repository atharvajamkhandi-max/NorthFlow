import numpy as np
import pandas as pd
from .audit import attach
from .features import kalman, future
from .evaluate import top, adjust
from .execution import outcomes


def test_arrival_removal_expiry():
    a, b = pd.to_datetime(["2026-04-15", "2026-05-15"])
    h = pd.DataFrame(
        dict(
            available=[a, b],
            expiry=[b, b + pd.Timedelta(days=45)],
            isin=["X", "Y"],
            industry=["A", "B"],
            confirmed=[True] * 2,
            conflict=[False] * 2,
        )
    )
    p = pd.DataFrame(
        {
            "date": pd.to_datetime(
                ["2026-04-14", "2026-04-15", "2026-05-15", "2026-06-30"]
            ),
            "isin": ["X", "X", "X", "Y"],
        }
    )
    assert attach(p, h).industry.fillna("-").tolist() == ["-", "A", "-", "-"]


def test_stop_first():
    h = np.zeros((3, 20), bool)
    l = h.copy()
    h[:, 1] = True
    l[0, 1] = True
    l[1, 0] = True
    l[2, 2] = True
    win, tie, pay = outcomes((h, l), np.ones(3), np.ones(3))
    assert pay.tolist() == [-0.05, -0.05, 0.07]
    assert tie.tolist() == [True, False, False]


def test_no_lookahead():
    x = pd.DataFrame({"a": np.sin(np.arange(60))})
    assert np.allclose(kalman(x)[:30], kalman(x[:30]))
    assert future(x, 20, "max").iloc[0, 0] == x.a.iloc[1:21].max()
    d = pd.DataFrame(
        dict(symbol=["Z", "A"], date=[1, 1], score=[3, 5], exit20=[0.2, np.nan])
    )
    assert top(d, "score", 1).symbol.tolist() == ["A"]


def test_multiple_comparison():
    p = pd.Series([0.003, 0.8, np.nan, 0.03])
    assert np.allclose(adjust(p).dropna(), [0.009, 0.8, 0.045])


def test_observed():
    from .sources import D, OUT
    import pytest

    if not (D / "event_review.parquet").exists():
        pytest.skip("Requires local SF02 cache")
    x = pd.read_parquet(D / "event_review.parquet").set_index(["symbol", "date"])
    rel = x.loc[("RELIANCE", pd.Timestamp("2024-10-28"))]
    assert (rel.factor == 2).all() and (rel.adjusted.abs() < 0.01).all()
    mot = x.loc[("TATAMOTORS", pd.Timestamp("2025-10-14"))]
    assert mot.remapped.all() and not mot.used.any()
    t = pd.read_csv(OUT / "fund_checks.csv")
    assert len(t) == 30 and t.difference_pp.abs().le(0.1).all()
    folds = pd.read_csv(OUT / "folds.csv")
    assert (folds.last_signal < folds.start).all()
