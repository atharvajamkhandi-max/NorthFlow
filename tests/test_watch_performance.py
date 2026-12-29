import json
import sqlite3
from datetime import datetime,timezone

import pandas as pd
import pytest

from analytics.watch_performance import update, trial_weights, grade


def test_freeze_maturity_and_retries(tmp_path):
    db=sqlite3.connect(':memory:')
    dates=pd.bdate_range('2025-01-01',periods=42).strftime('%Y-%m-%d')
    p=pd.DataFrame(dict(date=dates,symbol="A",open=100.,high=105.,low=95.,close=102.,volume=80000,delivery_quantity=20000))
    u=pd.DataFrame([dict(symbol="A",eligible=True,pattern="Tight flag",industry="A",reason="Qualified",avg_cr=2,shares=80000)])
    def run(n):
        p.head(n).to_sql('daily_prices',db,if_exists='replace',index=False)
        return update(db,u.assign(_day=dates[n-1]),tmp_path,datetime(2025,1,30,12,tzinfo=timezone.utc))
    first=run(22)
    assert first['groups'][0]['results']['1'] is None
    file=tmp_path/(dates[21]+'.json')
    frozen=file.read_bytes()
    assert run(22)==first
    assert file.read_bytes()==frozen
    next_day=run(23)
    assert next_day['groups'][0]['results']['1']['net']==pytest.approx(1.7)
    assert next_day['groups'][0]['results']['3'] is None
    p.loc[22,'close']=95.
    end=run(42)
    assert end['recent'][-1]['picks'][0]['net1']==pytest.approx(1.7)
    assert end['groups'][0]['results']['20']['n']==1


def test_late_list_and_untradable_bars(tmp_path):
    db=sqlite3.connect(':memory:')
    days=pd.bdate_range('2025-01-01',periods=22).strftime('%Y-%m-%d')
    p=pd.DataFrame(dict(date=days,symbol="A",open=100.,high=105.,low=95.,close=102.,volume=80000,delivery_quantity=20000))
    u=pd.DataFrame([dict(symbol="A",eligible=True,pattern="Tight flag",industry="A",reason="Qualified",avg_cr=2,shares=80000)])
    for n in (21,22):
        p.head(n).to_sql('daily_prices',db,if_exists='replace',index=False)
        result=update(db,u.assign(_day=days[n-1]),tmp_path,datetime(2025,3,1,tzinfo=timezone.utc))
    assert result['groups'][0]['results']['1'] is None
    bar=p.tail(1).set_index('symbol')
    assert grade([bar.assign(high=95.)],['A','B']).isna().all()


def test_trial_requires_mature_paired_dates():
    x=pd.DataFrame([dict(day=i,priority=True,near=True,lag=False,surge=b,qualified=False,tight=False,net5=4*b)
                    for i in range(40) for b in [False,True]])
    assert not trial_weights(x.iloc[:-1])
    assert trial_weights(x)=={'surge':.5}

