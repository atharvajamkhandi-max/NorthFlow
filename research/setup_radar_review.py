"""Replay individual pattern hypotheses with the new liquidity cutoffs."""
from dashboard.components.setup_groups import history
import pandas as pd
from dashboard.components.swing_momentum import oscillator

data = history()
dates = sorted(data.date.unique())[-400:]
data = data[data.date.isin(dates)]
def matrix(field):
    return data.pivot(index="date",columns="symbol",values=field).sort_index()

c, v, op = map(matrix, ["close","volume","open"])
eligible = (v.rolling(7).mean() >= 40000) & ((c*v).rolling(7).mean() > 1e7)
ema = c.ewm(span=21,adjust=False).mean()
trend = (c>ema) & (ema>ema.shift(5))
rsi = oscillator(c,14).reindex_like(c)
cool = (rsi.shift().rolling(20).max()>=70) & (rsi>=38) & (rsi<=48)
quiet = v.shift().rolling(5).median() < .85*v.shift(6).rolling(15).median()
tight = c.rolling(5).max()/c.rolling(5).min() <= 1.05
advance = c.shift(5)/c.shift(25)>1.08
flag = advance & quiet & tight & trend & rsi.ge(50) & rsi.le(70)
patterns = {"RSI reset":cool,"EMA reclaim":quiet & trend & (c.shift()<=ema.shift()),
            "Tight flag":flag,"RSI rebound":cool.shift(fill_value=False)&(rsi>rsi.shift())&(c>c.shift()),
            "Trend and contraction":trend & tight & quiet}
ret = c.shift(-5)/op.shift(-1)-1
baseline = ret.where(eligible).mean(axis=1)
print("Window",dates[-245],dates[-6],"through next open to fifth close. Gross. Close times volume proxy.")
for name,mask in patterns.items():
    hits=(mask & eligible).iloc[-245:-5]
    for part,window in enumerate([hits.iloc[:155],hits.iloc[160:]]):
        selected=window & ~window.shift().rolling(5,min_periods=1).max().fillna(0).astype(bool)
        values=ret.loc[window.index].where(selected).stack()
        excess=ret.loc[window.index].sub(baseline,axis=0).where(selected).stack()
        print(name,part,len(values),round(values.mean()*100,3),round(excess.mean()*100,3),round((values>0).mean()*100,2))
