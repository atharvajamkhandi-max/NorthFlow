import numpy as np
import pandas as pd
from analytics.math_panel import lead_lag
from analytics.math_replay import fit, standardize, interval


def test_peer_prediction_excludes_future():
    returns = pd.DataFrame(np.random.default_rng(42).normal(size=(90,7)))
    expected = lead_lag(returns,40)
    returns.iloc[70:] = 99
    actual = lead_lag(returns,40)
    pd.testing.assert_frame_equal(expected.iloc[:70],actual.iloc[:70])
    assert actual.iloc[:41].isna().all().all()
    assert np.isfinite(actual.iloc[60]).all()
    pd.testing.assert_frame_equal(lead_lag(returns+1,40),actual,atol=1e-10)


def test_training_only_transforms_and_probability_bounds():
    x=np.arange(100,dtype=float).reshape(50,2)
    train,test=standardize(x,np.array([[1.,2.],[1e9,np.nan]]))
    other,_=standardize(x,x)
    np.testing.assert_allclose(train,other)
    y=(x>50).astype(float)
    for logistic in (True,False):
        result=fit(train,y,test,logistic)
        assert np.all((result>=0)&(result<=1))
        assert (result[1]>result[0]).all()
    np.testing.assert_allclose(interval(pd.Series([2.]*55)),[2.,2.])
