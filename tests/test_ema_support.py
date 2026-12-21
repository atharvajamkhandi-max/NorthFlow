import numpy as np
import pandas as pd
from analytics.ema_support import support


def test_distinct_touches_and_pending_window():
    close = pd.Series(np.arange(100., 200.))
    bars = pd.DataFrame(dict(close=close, high=close+.2, low=close-.2))
    ema = close.ewm(span=20, adjust=False).mean()
    touches = [60, 61, 64, 75, 90, 98]
    bars.loc[touches, "low"] = ema.loc[touches]
    bars.loc[63, "high"] = 170
    bars.loc[90, "high"] = 220  # Touch bar high cannot confirm its own bounce.
    stats, events = support(bars, [20, 200], 50, 4, 5, .5)
    assert stats.EMA.tolist() == [20]
    assert events.Date.tolist() == [60, 75, 90, 98]
    assert events.Status.tolist() == ["Bounce", "Failed", "Failed", "Pending"]
    assert np.isclose(stats.Rate.iloc[0], 100/3)
    assert 0 < stats.Score.iloc[0] < stats.Rate.iloc[0]
    recent, _ = support(bars, [20], 15, 4, 5, .5)
    assert recent.Touches.iloc[0] == 2
    assert pd.isna(recent.Score.iloc[0])


def test_downtrend_cannot_generate_support():
    close = pd.Series(np.arange(200., 100., -1))
    bars = pd.DataFrame(dict(close=close, high=close+20, low=close-.2))
    stats, events = support(bars, [9, 11, 20, 50], 100, 3, 5, .5)
    assert events.empty
    assert stats.Rate.isna().all()
