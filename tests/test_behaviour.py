import pandas as pd
from analytics.behaviour import strikes


def episode():
    c=pd.DataFrame({0:[95.]*21+[105.,98.,99.,102.,97.,103.]})
    v=pd.DataFrame({0:[100.]*21+[250.,80.,70.,180.,70.,175.]})
    r=c*0+65
    r.iloc[22]=44
    first=c<0
    first.iloc[21]=True
    return c,c+1,c-1,v,r,first,c*0+100


def test_first_reclaim_and_prefix():
    args=episode()
    back,strict=strikes(*args)
    assert strict.index[strict[0]].tolist()==[24]
    assert back.equals(strict)
    assert strikes(*(z.iloc[:25] for z in args))[1].equals(strict.iloc[:25])


def test_weak_reclaim_deep_failure_and_rsi():
    for ix,index,value in [(3,24,50),(2,22,92),(4,22,66),(3,22,300)]:
        args=episode()
        args[ix].iloc[index]=value
        back,strict=strikes(*args)
        assert back.iloc[24,0] and not strict.iloc[24,0]
