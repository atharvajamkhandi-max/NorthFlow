"""Run with python -m analytics.two_year after analytics.prepare_history."""
from pathlib import Path
import os
import numpy as np
import pandas as pd
from analytics import radar
from analytics.setup_patterns import evaluate, FAMILIES
from analytics.screen_shadow import W

ROOT=Path("data")
CACHE=Path(os.environ.get("NORTHFLOW_REPLAY_DIR","replay_cache"))

def study(item):
    symbol,b,calendar=item
    b=b.set_index("date").sort_index()
    b=b[(b[["open","high","low","close"]]>0).all(axis=1)&(b.high>=b[["open","close","low"]].max(axis=1))&(b.low<=b[["open","close"]].min(axis=1))]
    c,v=b.close,b.volume
    ema=c.ewm(span=20,adjust=False).mean()
    b["reclaim"]=(b.low<=ema)&(c>ema)
    b["fast"]=c>ema
    b["slow"]=c>c.ewm(span=50,adjust=False).mean()
    b["rs"]=100*c.pct_change(20)
    b["vol"]=v/v.shift().rolling(20,min_periods=5).mean().replace(0,np.nan)
    b["br"]=c>b.high.shift().rolling(20,min_periods=5).max()
    b["age"]=np.arange(len(b))
    b["Quality"]=None
    b["delivery_ok"]=b.delivery_percentage.notna()
    parts=[]
    for _,g in b.groupby(b.index.to_series().diff().dt.days.gt(10).cumsum()):
        if len(g)<30 or g.volume.max()<40000:
            continue
        s=evaluate(g,14,levels=False)
        t=radar.observe(g,None,study=s.copy())
        idx=pd.Series(calendar.get_indexer(g.index),index=g.index)
        t["Liquid"] &= idx.diff(6).eq(6)
        c,v,e,r=g.close,g.volume,s["EMA 21"],s.RSI
        quiet=v.shift().rolling(5).median()<.85*v.shift(6).rolling(15).median()
        eff=(c.shift(5)-c.shift(25))/c.diff().abs().shift(5).rolling(20).sum().replace(0,np.nan)
        s["Base-to-Boost"] &= quiet | (s["Relative volume"]>=1.2)
        s["EMA 21 pullback"]=quiet&(c>g.high.shift())&(r>r.shift())&(eff>.2)&(g.low.rolling(4).min()<=e*1.015)&(c>e)
        s["RSI cooldown"]=(r.shift().rolling(20).max()>=70)&r.between(38,48)&~s["North Reset"]
        s["Tight flag"]=quiet&(c.rolling(5).max()<=1.05*c.rolling(5).min())&(c>e)&(e>e.shift(5))&r.between(50,70)&(c.shift(5)>1.08*c.shift(25))
        labels=pd.Series("",index=g.index)
        for k in FAMILIES+["EMA 21 pullback","RSI cooldown","Tight flag"]:
            labels.loc[s[k]]+=k+" + "
        good=t.Liquid&idx.diff(64).eq(64)
        b.loc[g.index[good],"Quality"]=labels[good].str.rstrip(" +")
        parts.append(t[["Liquid","Stage","Setup","Impulse","Quiet","Breakout","Hidden accumulation","Delivery accumulation","Day %","5d %","EMA gap %"]])
    result=b[["symbol","close","high","volume","age","vol","rs","fast","slow","br","reclaim","Quality","delivery_ok"]]
    return result.join(pd.concat(parts)) if parts else result

def build():
    d=pd.read_parquet(ROOT/"chart_history")
    data=pd.read_parquet(CACHE/"trades.parquet")
    valid=pd.read_parquet(CACHE/"benchmark.parquet").dropna().index
    warm=d[d.date<valid.min()]
    # Remove holiday copies before EMA initialization.
    copied=warm.groupby("date").volume.sum().diff().eq(0)
    d=d[d.date.isin(valid.union(copied.index[~copied]))].merge(data,how="left")
    cal=pd.DatetimeIndex(sorted(d.date.unique()))
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(max_workers=4) as pool:
        parts=[]
        for i,r in enumerate(pool.map(study,((sym,g,cal) for sym,g in d.groupby("symbol")),chunksize=12)):
            if i%500==0: print(i,flush=True)
            parts.append(r)
    m=pd.concat(parts).reset_index()
    m.to_parquet(CACHE/"clean_features.parquet",index=False)

if __name__=="__main__":
    build()
