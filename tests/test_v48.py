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

