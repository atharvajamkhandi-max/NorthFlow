import numpy as np
import pandas as pd
from .engine import peers, sector, outcomes
from .replay import top, interval
from .fit import standardize, fit


def test_peers():
    r = pd.DataFrame([[0.5, 0.01, 0.01, 0.01, 0.01], [0.9, 0.01, 0.01, 0.01, np.nan]])
    assert np.isclose(peers(r).iloc[0, 0], 0.01)
    assert peers(r).iloc[1].isna().all()
    w = r * 0 + 1
    w.iloc[0, 0] = 500
    port = sector(r, w)
    assert port.capped.iloc[0] < port.liquid.iloc[0]
    assert port.iloc[1].isna().all()


def test_execution_and_missing():
    c = pd.DataFrame({0: np.ones(22) * 100})
    hi = c + 1
    lo = c - 1
    hi.iloc[0] = 200
    hi.iloc[1] = 108
    lo.iloc[1] = 94
    x = outcomes(c, c, hi, lo)
    assert np.isclose(x["peak20"].iloc[0, 0], 0.08)
    assert x["stopFirst"].iloc[0, 0] == 0
    assert pd.isna(x["peak20"].iloc[2, 0])
    hi.iloc[1] = lo.iloc[1] = 100
    assert pd.isna(outcomes(c, c, hi, lo)["open20"].iloc[0, 0])


def test_no_future_exclusion():
    d = pd.DataFrame(
        dict(date=[1, 1], symbol=["B", "A"], score=[5, 5], peak20=[0.3, np.nan])
    )
    assert top(d, "score", 1).symbol.tolist() == ["A"]
    assert np.isnan(interval(pd.Series([0]))[0])


def test_scaling():
    x = np.arange(100).reshape(-1, 1)
    a, b = standardize(x, np.array([[500]]))
    assert np.allclose(a, standardize(x, np.array([[-500]]))[0])
    assert fit(a, (x > 50).astype(float), b)[0, 0] > 0.5
