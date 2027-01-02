import pandas as pd
import pytest
from analytics.experts import HS,EX,choose,winners,weights,settle,summary,seed

def test_router_matches_archive_and_ignores_unmatured_returns():
    state=seed('state').set_index('date')
    for h,source in zip(HS,['Hybrid','Hybrid','Hybrid','Switch']):
        assert choose(state,h)==(True,source)
        masked=state.copy()
        for m in ['Hybrid','Timed Hybrid','Switch','V4.4']:
            masked.loc[masked.index[-h-2:],m+str(h)]=-999
        assert choose(masked,h)==(True,source)

def test_learning_lag_and_minimum_history():
    days=pd.date_range('2020-01-01',periods=68)
    frame=pd.DataFrame({'date':days,'sector':'A',**{k:int(k=='Bounce') for k in EX}})
    frame.loc[60:,'Safety']=5000
    assert winners(frame,days[:-1])=={}
    assert winners(frame,days)=={'A':'Bounce'}

def test_portfolio_cash_and_marking():
    names=list('ABCDE')
    book=dict(slots={'5':dict(limit=2,source='Switch',scale=.25)},top=names,sector=names,adaptive=names[::-1],timed=2,plus={},experts={},cells={},forward=True,market='Mixed')
    dates=pd.date_range('2027-01-04',periods=5)
    b=pd.DataFrame(dict(date=dates,symbol='A',close=110,open=100,high=111,low=98,breaks=False)).set_index(['symbol','date'])
    result=settle(book,5,b,dates)
    assert result['stats']['Adaptive Switch']['net']==pytest.approx(1.88)
    assert result['stats']['Adaptive Experts']['net']==0
    book['slots']['5']['source']='V4.4'
    assert sum(weights(book,5)['Adaptive Experts'].values())==pytest.approx(.25)
    book['forward']=False
    assert not summary({'2027-01-01':book},{'2027-01-01/5':result})

