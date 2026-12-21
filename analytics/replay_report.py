"""Causal two-year signal replay. Run after analytics.prepare_history and analytics.two_year."""
from analytics.two_year import CACHE, ROOT, W
import pandas as pd
import numpy as np
import sqlite3

START="2024-12-18"
END="2026-12-18"
TEST="2026-07-01"

def prepare():
    x=pd.read_parquet(CACHE/"clean_features.parquet")
    db=sqlite3.connect("file:data/market_flow.db?mode=ro",uri=True)
    industries=pd.read_sql("SELECT symbol,industry FROM stocks WHERE active=1",db).set_index("symbol").industry
    db.close()
    idx=pd.read_parquet(CACHE/"benchmark.parquet").dropna()
    dates=idx.index[(idx.index>START)&(idx.index<=END)]
    m=x[x.date.isin(dates)&x.symbol.isin(industries.index)&(x.volume>0)].copy()
    del x
    m.sort_values(["date","symbol"],inplace=True,ignore_index=True)
    m["industry"]=m.symbol.map(industries)
    m["rs"]-=m.date.map(idx["nifty smallcap 250"].pct_change(20)*100)
    m["vol"]=m.vol.fillna(1)
    m["v3.2"]=(100*W["breadth_50"]*m.slow+W["relative_strength_20d"]*((m.rs.fillna(0)+15)/30*100).clip(0,100)
          +100*W["breadth_20"]*m.fast+W["volume_strength"]*(m.vol/2*100).clip(0,100)).round(1)
    m["Technical"]=40*m.br+20*m.fast+20*m.slow+20*(m.vol>=2)
    m["50/50"]=(m["v3.2"]+m.Technical)/2
    m["Market divergence"]=(m.date.map(idx["nifty 500"].pct_change(5))<0)&(m["5d %"]>0)&(m["EMA gap %"]>=0)
    liq=m.Liquid.eq(True)
    keys=[m.date,m.industry]
    count=lambda flag:(liq&flag).groupby(keys).transform("sum")
    peers=count(liq)
    surges=count(m.Impulse.eq(True))
    m["Ignition"]=(surges>=3)&(surges>=.2*peers)&(count(m["Day %"]>0)>=.6*peers)
    h=m.pivot(index="date",columns="symbol",values="high").reindex(dates)
    pos=(dates.get_indexer(m.date),h.columns.get_indexer(m.symbol))
    m["pos"]=pos[0]
    for n in [15,20]:
        high=h.iloc[::-1].shift().rolling(n,min_periods=n).max().iloc[::-1]
        m["peak"+str(n)]=100*(high.to_numpy()[pos]/m.close-1)
    return m,dates

def filters(m):
    q=m["v3.2"]
    masks={"EMA 20 reclaim":m.reclaim,"Model ≥50":q>=50,"Model ≥80":q>=80,
        "20D breakout":m.br,"RS >70%":m.rs>70,"RS >20%":m.rs>20,
        "Volume >2×":m.vol>2,"Above EMA 20 & 50":m.fast&m.slow,"Model ≥80 + breakout":(q>=80)&m.br}
    for arm in ["v3.2","Technical","50/50"]:
        masks[arm]=m.groupby("date")[arm].rank(method="first",ascending=False)<=20
    for cutoff in [50,60,70,80,90]:
        masks[f"Reclaim + v3.2 ≥{cutoff}"]=m.reclaim&(q>=cutoff)
    masks["Reclaim ranked by v3.2 · top 20"]=q.where(m.reclaim).groupby(m.date).rank(method="first",ascending=False)<=20
    masks["Reclaim within v3.2 top 20"]=m.reclaim&masks["v3.2"]
    masks["All active traded"]=m.close>0
    for k,v in masks.items():
        yield k,np.flatnonzero(v)
    liquid=m[m.Liquid.eq(True)]
    for key in ["Delivery accumulation","Hidden accumulation","Impulse","Quiet","Ignition","Market divergence","Breakout"]:
        yield "Radar · "+key,liquid.index[liquid[key].eq(True)]
    catalogue=set(pd.read_parquet(ROOT/"suggestions.parquet",columns=["screen"]).screen)
    for key in ["Stage","Setup","Quality"]:
        f=liquid[key].dropna()
        if key=="Setup":
            f=f.str.split(" | ",regex=False).explode()
        for name,values in f.groupby(f):
            label=key+" · "+name
            if label in catalogue:
                yield label,values.index

def summarize(m,dates):
    results=[]
    hold=dates.searchsorted(TEST)
    for name,ids in filters(m):
        f=m.loc[ids,["date","symbol","pos","peak15","peak20"]]
        for n in (15,20):
            peak="peak"+str(n)
            mature=f[f.pos+n<len(dates)]
            for period,part in [("Full",mature),("Development",mature[mature.pos+n<hold]),("Holdout",mature[mature.pos>=hold])]:
                a=part.dropna(subset=[peak])
                y=a[peak]
                results.append(dict(screen=name,period=period,sessions=n,signals=len(part),complete=len(y),
                  dates=a.date.nunique(),stocks=a.symbol.nunique(),hit5=100*y.ge(5-1e-9).mean(),
                  hit7=100*y.ge(7-1e-9).mean(),median_peak=y.median(),
                  daily_hit7=100*y.ge(7-1e-9).groupby(a.date).mean().mean(),
                  coverage=100*len(y)/max(1,len(part))))
    return pd.DataFrame(results)

if __name__=="__main__":
    m,dates=prepare()
    print(dates[0],dates[-1],len(dates),len(m),m.symbol.nunique(),m.delivery_ok.mean(),flush=True)
    m["blended"]=m["50/50"]
    m[["date","symbol","blended","reclaim","v3.2","peak15","peak20","vol","industry","pos"]].to_parquet(CACHE/"candidates.parquet",index=False)
    report=summarize(m,dates)
    catalogue=set(pd.read_parquet(ROOT/"suggestions.parquet",columns=["screen"]).screen)
    assert not catalogue-set(report.screen), catalogue-set(report.screen)
    report.round(3).to_csv(CACHE/"two-year.csv",index=False,encoding="utf-8-sig")
    for period in ["Development","Holdout","Full"]:
        a=report[(report.period==period)&(report.sessions==20)]
        print(period,a[(a.complete>=200)&(a.dates>=40)&(a.coverage>=90)].nlargest(6,"hit7")[["screen","complete","hit5","hit7"]])
