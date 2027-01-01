import pandas as pd
import pytest
from analytics.v48 import mark,load

def test_v48_delay_price_and_missing():
    d=pd.date_range('2026-01-01',periods=2)
    b=pd.DataFrame(dict(open=[100,103],high=[110,140],low=[97,100],close=[103,112],breaks=False),index=d)
    rows=[{'symbol':'A'},{'symbol':'B'}]
    assert mark(rows,d[:1],{'A':b},2)==[]
    assert mark(rows,d,{'A':b},2)==[['A',11.4,40.0]]
    assert mark(rows,d,{'A':b.iloc[:1]},2)==[]
    b.loc[d[1],'breaks']=True
    assert mark(rows,d,{'A':b},2)==[]

def test_v48_hide_stale():
    assert load('1900-01-01') is None


def test_forward_freeze_and_comparison(tmp_path,monkeypatch):
    import json
    from analytics import v48
    monkeypatch.setattr(v48,'BOOK',tmp_path)
    d=pd.bdate_range('2027-01-01',periods=6)
    df=pd.DataFrame(dict(date=d,symbol='TEST',open=100.,high=145.,low=99.,close=110.,breaks=False))
    monkeypatch.setattr(v48,'history',lambda:(str(d[-1].date()),df))
    rows=[dict(symbol='TEST',**dict.fromkeys(v48.MODELS,1))]
    for day in [d[0],d[-1]]:
        (tmp_path/f'{day.date()}.json').write_text(json.dumps(rows))
    v48.run()
    before=(tmp_path/'results.json').read_bytes()
    stats=v48.load(d[-1])['stats']
    assert set(stats)=={'1','3','5'}
    assert set(stats['5'])==set(v48.MODELS)
    assert stats['5']['Balanced']['ranks']['1']==[1,1,9.4,1,1,1,1,1,1,1,1]
    df['close']=105.
    v48.run()
    assert before==(tmp_path/'results.json').read_bytes()
