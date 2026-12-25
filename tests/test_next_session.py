import pandas as pd
from analytics.next_session import shortlist


def sample():
    names = list("ABCD")
    u = pd.DataFrame(dict(symbol=names,industry="Alpha",reason="No pattern",eligible=True,avg_cr=2,shares=50000))
    p = pd.DataFrame([(day,name,100 if day<20 or name=="A" else 104,101 if day<20 else 105,95,50000,200 if day==20 else 100)
                      for name in names for day in range(21)],
                     columns="date symbol close high low volume delivery_quantity".split())
    return p,u


def test_peer_lag_excludes_self_and_baseline_excludes_today():
    p,u=sample()
    row=shortlist(p,u).set_index("symbol").loc["A"]
    assert row.lag and row.priority and row.near and row.surge
    assert row.peers==3 and round(row.peer,2)==4 and row.multiple==2
    assert "A " not in row.leaders and row.observations==20


def test_no_promotion_from_spike_or_missing_baseline():
    p,u=sample()
    p.loc[p.date<9,"delivery_quantity"]=None
    u.loc[3,"shares"]=39000
    result=shortlist(p,u)
    assert not result.surge.any() and not result.lag.any()
    assert "D" not in set(result.symbol)
    p,u=sample()
    p.loc[(p.date==20)&(p.symbol=="A"),"close"]=96
    row=shortlist(p,u).set_index("symbol").loc["A"]
    assert row.surge and not row.priority


def test_bad_delivery_and_missing_bar():
    p,u=sample()
    p.loc[p.date==20,"delivery_quantity"]=60000
    p=p[~((p.date==12)&(p.symbol=="B"))]
    result=shortlist(p,u)
    assert result.qty.isna().all() and not result.surge.any()
    assert "B" not in set(result.symbol)
