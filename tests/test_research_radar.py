import pandas as pd
import numpy as np
from analytics.radar import delivery_signal, enrich, similar, outcomes, observe, review, FEATURES


def test_delivery_gap_and_missing_recent():
    d=pd.Series([40.]*6+[np.nan]+[60.]*3)
    v=pd.Series([100.]*10)
    assert delivery_signal(d,v,v)[1].iat[-1]
    d.iloc[-1]=np.nan
    assert not delivery_signal(d,v,v)[1].iat[-1]


def test_peer_cluster_excludes_illiquid():
    date=pd.date_range("2026-01-01",periods=6)
    rows=pd.DataFrame(dict(date=[date[-1]]*4,industry="Test",Liquid=[True]*3+[False],
        Impulse=[True]*4,Breakout=False,Risk="",**{"Day %":3,"5d %":1,"EMA gap %":1}))
    assert enrich(rows,pd.Series(range(6,0,-1),index=date)).Ignition.all()
    rows.loc[0,"Impulse"]=False
    assert not enrich(rows,pd.Series(range(6,0,-1),index=date)).Ignition.any()
    assert rows["Market divergence"].all()


def test_path_and_matching():
    f=pd.DataFrame(dict(date=pd.date_range("2026-01-01",periods=10),symbol="TEST",Close=range(10,20),
        Liquid=True,Setup="A",Risk="",Ignition=False,**{"Index 5d %":1},**FEATURES))
    assert len(similar(f,"TEST",3))==1
    assert similar(f,"TEST",3).date.max()<f.date.iloc[-4]
    assert review(f,3,"Pattern").Signals.sum()==1
    assert outcomes(f,60)["Forward %"].isna().all()
    f.loc[1,"Close"]=np.nan
    assert np.isnan(outcomes(f,3)["Forward %"].iat[0])


def test_causal_and_failure():
    close=np.linspace(100,120,90)
    b=pd.DataFrame(dict(open=close,close=close,high=close+1,low=close-1,volume=50000,
        turnover=11000000,delivery_percentage=50),index=pd.date_range("2026-01-01",periods=90))
    b.iloc[-2,b.columns.get_loc("high")]=140
    f=observe(b,None)
    assert "Lost breakout" in f.Risk.iloc[-2]
    assert f.Stage.iloc[-2]=="Invalidated"
    pd.testing.assert_frame_equal(f.iloc[:-1],observe(b.iloc[:-1],None))
