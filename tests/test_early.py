import numpy as np
import pandas as pd
from analytics.next_session import shortlist
from analytics.watch_detail import detail
from analytics.watch_performance import summary, DAYS


def sample():
    u=pd.DataFrame(dict(symbol=['A'],eligible=True,shares=40000,avg_cr=1.01,industry='Demo',reason='Qualified'))
    p=pd.DataFrame(dict(symbol='A',date=pd.date_range('2025-01-01',periods=21),open=100,close=100,
                        high=[102]*16+[101]*5,low=[98]*16+[99]*5,volume=50000,
                        delivery_quantity=[10000.]*18+[18000.]*3))
    return p,u


def test_partial_delivery_and_membership():
    p,u=sample()
    p.loc[12,'delivery_quantity']=np.nan
    x=shortlist(p,u).iloc[0]
    assert x.quiet and x.held and x.priority and 0<=x.quality<=100
    p.loc[13,'delivery_quantity']=np.nan
    assert not shortlist(p,u).iloc[0].quiet
    p.loc[13,'delivery_quantity']=10000
    p.loc[20,'delivery_quantity']=np.nan
    assert not shortlist(p,u).iloc[0].quiet
    assert shortlist(p,u.assign(shares=39999)).empty


def test_profile_short_and_flat():
    p,_=sample()
    assert detail(p,None)=={}
    d=pd.concat([p,p.assign(date=p.date+pd.Timedelta(days=21))])
    ctx=detail(d,None)
    assert len(ctx['path'])==42 and ctx['line']==[]


def test_old_snapshots_have_no_experimental_results():
    df=pd.DataFrame(dict(pattern='',priority=True,prime=[np.nan,True],day=['2025-01-01','2025-01-02']))
    for n in DAYS:
        df[f'net{n}']=[-10,2]
    groups={r['name']:r for r in summary(df)}
    assert groups['Prime']['results']['5']['net']==2
    assert groups['Priority']['total']==2
