import pandas as pd
from .audit import rating, FIELDS


def test_rating():
    df=pd.DataFrame([[1,10,1,2,1],[1,2,1,2,1],[1,-3,0,0,1],
                     [0,-15,0,0,1],[0,0,0,0,1],[1,None,1,2,5]],columns=FIELDS)
    r=rating(df)
    assert list(r.rating)==['STRONG BUY','BUY','NEUTRAL','AVOID','REDUCE','Unknown']
    assert pd.isna(r.score.iloc[-1])
