import numpy as np
import pandas as pd
import pytest
from analytics.setup_patterns import evaluate, rsi, ALL_FAMILIES
from analytics.intraday_watch import watch


def sample(n=160):
    rng=np.random.default_rng(123)
    close=pd.Series(100+np.cumsum(rng.normal(.3,1,n)),
                    index=pd.date_range("2025-01-01",periods=n,freq="B"))
    return pd.DataFrame({"open":close-.1,"high":close+1,"low":close-1,"close":close,"volume":1e6})


def test_prefix_invariance():
    b=sample()
    full=evaluate(b)
    for n in (65,90,121):
        pd.testing.assert_frame_equal(full.iloc[:n],evaluate(b.iloc[:n]))


def test_rsi_period_and_constant_series():
    x=sample().close
    assert not rsi(x,9).equals(rsi(x,14))
    assert rsi(pd.Series([3.]*40),14).dropna().eq(50).all()
    assert rsi(pd.Series(range(1,41),dtype=float),9).dropna().eq(100).all()


def test_ipo_not_inferred_from_short_history():
    b=sample(80)
    assert not evaluate(b)["IPO Launchpad"].any()


def test_reject_bad_ohlc():
    b=sample()
    b.iloc[-1,b.columns.get_loc("high")]=1
    with pytest.raises(ValueError):
        evaluate(b)


def test_intraday_no_buying_no_watch():
    b=sample()
    b["close"]=np.linspace(200,100,len(b))
    assert watch(b) is None


def test_intraday_holding_is_not_fresh_cross_only(monkeypatch):
    import analytics.intraday_watch as module
    b=sample(60)
    b["close"]=np.linspace(100,130,len(b))
    values=pd.Series([60.]*60,index=b.index)
    values.iloc[-15]=78
    values.iloc[-2:]=[43,42]
    monkeypatch.setattr(module,"rsi",lambda close,period: values)
    found=watch(b,(38,48))
    assert found["Status"]=="Holding"
    values.iloc[-2:]=[52,44]
    assert watch(b,(38,48))["Status"]=="Arriving"
    values.iloc[-2:]=[44,50]
    assert watch(b,(38,48))["Status"]=="Recovering"
    assert watch(b,(38,48),False) is None


def test_weekly_excludes_unfinished_week():
    from dashboard.components.setup_groups import timeframe_bars
    b=sample(70).reset_index(names="date")
    last=b.date.iloc[-1]
    end=last-pd.Timedelta(days=(last.weekday()-2)%7)
    out=timeframe_bars(b,end,"Weekly")
    assert (out.index<=end).all()
    assert all(out.index.weekday==4)


def test_setup_families_have_boolean_flags():
    x=evaluate(sample())
    assert x[ALL_FAMILIES].notna().all().all()
    assert x[ALL_FAMILIES].dtypes.eq(bool).all()


def test_fast_latest_matches_full_history():
    b=sample(400)
    pd.testing.assert_series_equal(evaluate(b).iloc[-1],evaluate(b,latest_only=True).iloc[-1])



def test_execution_respects_gap_and_ambiguous_bar():
    from research.replay_setup_groups import outcome
    b=pd.DataFrame({"open":[100.,100.,100.],"high":[101.,121.,101.],
                    "low":[99.,89.,99.],"close":[100.,110.,100.]})
    result=outcome(b,{"Stop reference":90.},0,1)
    assert result[2]=="Stop"
    assert result[1]==pytest.approx(-.1)
    b.loc[1,["high","low"]]=[105.,95.]
    b.loc[2,["open","high","low"]]=[125.,130.,85.]
    assert outcome(b,{"Stop reference":90.},0,1)[2]=="Target"
    b.loc[2,["open","high","low"]]=[85.,95.,80.]
    assert outcome(b,{"Stop reference":90.},0,1)[1]==pytest.approx(-.15)
