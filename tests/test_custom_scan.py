import pandas as pd
import numpy as np
from analytics.custom_scan import pack, indicator, evaluate


def sample():
    dates=pd.bdate_range("2026-01-01","2026-03-10")
    x=pd.DataFrame(dict(date=dates,symbol="A",close=np.arange(len(dates))+1.,volume=10))
    x["open"]=x["high"]=x["low"]=x.close
    return pd.concat([x,x.tail(3).assign(symbol="B")],ignore_index=True)


def test_completed_bars():
    data=sample()
    weekly=pack(data,"2026-03-04","Weekly")
    assert weekly["date"].A.iloc[-1]==pd.Timestamp("2026-02-27")
    assert weekly["volume"].A.iloc[-1]==50
    monthly=pack(data,"2026-03-04","Monthly")
    assert len(monthly["close"])==2
    daily=pack(data,"2026-03-10","Daily")
    assert indicator(daily,"RSI",14,26,9).A.iloc[-1]==100
    assert indicator(daily,"SMA",5,26,9).B.isna().all()
    fast=indicator(daily,"EMA",12,26,9)
    slow=indicator(daily,"EMA",26,26,9)
    pd.testing.assert_frame_equal(indicator(daily,"MACD",12,26,9),fast-slow)


def test_groups_and_offsets():
    data=sample()
    load=lambda tf:pack(data,"2026-03-10",tf)
    meta=pd.DataFrame({"Sector":["Bank","IT"]},index=["A","B"])
    side=dict(field="Close",tf="Daily",lag=0,n=5,slow=26,signal=9)
    rule=dict(a=side,b=dict(side,field="SMA",tf="Weekly"),factor=1,op=">")
    spec=dict(sector="",join="ALL",groups=[dict(mode="ALL",rules=[rule])])
    assert list(evaluate(spec,meta,load)[0].index)==["A"]
    rule["op"]="Crosses above"
    rule["b"]=dict(field="Number",value=len(data)-4)
    assert len(evaluate(spec,meta,load)[0])==2
    spec["sector"]="IT"
    assert list(evaluate(spec,meta,load)[0].index)==["B"]
    side["lag"]=1
    assert evaluate(spec,meta,load)[0].empty
