import json
import pandas as pd
import pytest
from analytics import experimental as exp

def test_orders_and_accounting():
    dates=pd.date_range('2027-01-04',periods=4)
    bars=pd.DataFrame(dict(date=dates,symbol='X',open=[102,98,101,110],high=[103,102,111,117],low=[97,97,100,109],close=[98,101,110,115],breaks=False)).set_index(['symbol','date'])
    row={'symbol':'X','entry':'Strike','close':102,'pivot':100,'high':105,'tags':['EMA'],'V4.8':1,'V5.3':1,'warning':True}
    book=dict(rows=[row],forward=True,market='Mixed',exposure=.5)
    assert exp.trigger(row,bars.loc['X'])==2
    assert exp.trigger(dict(row,entry='Reclaim'),bars.loc['X'])==3
    assert exp.trigger(dict(row,entry='Pullback'),bars.loc['X'])==2
    assert exp.mark(book,bars,dates[:2])[0][1] is None
    result=exp.mark(book,bars,dates)
    assert result[0][1]==pytest.approx(100*(115/101-1)-.6,abs=.00001)
    ledger={'2027-01-01/4':result}
    stats=exp.aggregate({'2027-01-01':book},ledger)
    value=next(r for r in stats if r['market']=='Mixed' and r['setup']=='EMA' and r['model']=='V5.5')
    assert value['net']==pytest.approx(result[0][1]*.5,abs=.0001)
    book['forward']=False
    assert exp.aggregate({'2027-01-01':book},ledger)==[]

def test_freeze_and_replay(tmp_path,monkeypatch):
    dates=pd.date_range('2027-01-04',periods=4)
    bars=pd.DataFrame(dict(date=dates,symbol='X',open=100,close=101,high=102,low=99,breaks=False))
    monkeypatch.setattr(exp,'BOOK',tmp_path)
    monkeypatch.setattr(exp,'history',lambda: ('2027-01-07',bars))
    row={'symbol':'X','entry':'Open','tags':['Other'],'V4.8':1,'V5.3':1,'warning':False}
    for day in ['2027-01-04','2027-01-07']:
        (tmp_path/(day+'.json')).write_text(json.dumps(dict(day=day,rows=[row],forward=True,market='Mixed',exposure=1)))
    exp.run()
    original=(tmp_path/'results.json').read_bytes()
    assert set(json.loads(original))=={'2027-01-04/1','2027-01-04/3'}
    exp.run()
    assert original==(tmp_path/'results.json').read_bytes()
    assert exp.load('2027-01-05') is None

