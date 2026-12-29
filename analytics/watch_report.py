"""Evaluate saved offline panel with equal signal-date weighting."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
from analytics.watch_performance import DAYS, COST, FACTORS, GROUPS, annotate, summary, write_json, ROOT


def interval(series):
    s=series.dropna().to_numpy()
    if len(s)<40:
        return np.nan,np.nan
    starts=np.random.default_rng(42).integers(len(s),size=(1500,(len(s)+19)//20))
    values=s[(starts[:,:,None]+np.arange(20))%len(s)].reshape(1500,-1)[:,:len(s)]
    return np.percentile(values.mean(axis=1),[2.5,97.5])


def run(folder):
    x=annotate(pd.read_parquet(folder/'watch_replay.parquet'))
    good=pd.read_parquet(folder/'eligible.parquet')
    d=pd.read_parquet(folder/'panel.parquet')
    cal=good.index
    def matrix(field):
        return d.pivot(index='date',columns='symbol',values=field).reindex(index=cal,columns=good.columns)
    o,c,h,l,v=[matrix(k) for k in ('open','close','high','low','volume')]
    i,j=cal.get_indexer(x.day),good.columns.get_indexer(x.symbol)
    assert min(i)>=0 and min(j)>=0
    x['entry']=o.shift(-1).to_numpy()[i,j]
    for n in DAYS:
        raw=100*(c.shift(-n)/o.shift(-1)-1)-COST
        ok=(h.shift(-1)>l.shift(-1))&v.rolling(n).min().shift(-n).gt(0)
        net=raw.where(ok)
        x['net'+str(n)]=net.to_numpy()[i,j]
        x['raw'+str(n)]=raw.to_numpy()[i,j]
        x['pool'+str(n)]=x.day.map(net.where(good).mean(axis=1))
        x['mature'+str(n)]=i<len(cal)-n
        x['jump'+str(n)]=c.pct_change(fill_method=None).abs().rolling(n).max().shift(-n).gt(.25).to_numpy()[i,j]
    # Reproduce the trial without future outcomes. A five-day return first known at
    # today's close can only affect a watchlist made at or after that close.
    a=x[x.priority & x.net5.notna()]
    x['trial_score']=x.points.astype(float)
    for factor in FACTORS:
        p=a.groupby(['day',factor]).net5.mean().unstack().reindex(index=cal,columns=[False,True])
        delta=(p[True]-p[False]).clip(-5,5).shift(5)
        n=delta.notna().cumsum()
        w=(delta.fillna(0).cumsum()/(n+60)).clip(-.5,.5).where(n>=40,0).round(4)
        x['trial_score']+=x[factor]*x.day.map(w)
    x['trial']=False
    trial=x[x.priority].sort_values('trial_score',ascending=False,kind='stable').groupby('day').head(10)
    x.loc[trial.index,'trial']=True
    x['order']=x.groupby('day').cumcount()+1
    report=dict(start=str(x.day.min().date()),day=str(x.day.max().date()),sessions=x.day.nunique(),groups=summary(x))
    write_json(ROOT/'watch_replay.json',report)
    groups={k:x[v] for k,v in GROUPS.items()}
    for pattern in sorted(set(x.pattern.str.split(' + ',regex=False).explode())-{''}):
        groups['Priority / '+pattern]=x.priority & x.pattern.str.split(' + ',regex=False).map(lambda a:pattern in a)
    groups['Priority without delivery signal']=x.priority&~x.surge
    results=[]
    for period,mask in [('Full',x.day.notna()),('Recent',x.day.ge('2026-07-01')),('Reported turnover',x.reported)]:
        for name,flag in groups.items():
            b=x[mask&flag]
            for n in DAYS:
                k=str(n)
                z=b[b['mature'+k]]
                g=z.dropna(subset=['net'+k]).groupby('day')
                avg=g['net'+k].mean()
                if avg.empty:continue
                delta=avg-g['pool'+k].mean()
                lo,hi=interval(delta)
                clean=z[~z['jump'+k]].groupby('day')['net'+k].mean()
                results.append([period,name,n,len(z),int(g.size().sum()),len(avg),avg.mean(),
                    100*g['net'+k].apply(lambda y:y.gt(0).mean()).mean(),delta.mean(),lo,hi,
                    clean.mean(),z.groupby('day')['raw'+k].mean().mean()])
    res=pd.DataFrame(results,columns='period group horizon mature evaluated dates net win excess lo hi no_large_jumps endpoints'.split())
    res.to_csv(folder/'watch_results.csv',index=False)
    x.to_csv(folder/'watch_observations.csv.gz',index=False,compression='gzip',float_format='%.5f')
    for n in DAYS:
        y='net'+str(n)
        diff=x[x.trial].groupby('day')[y].mean()-x[x.top].groupby('day')[y].mean()
        print(n,'trial difference',diff.mean(),interval(diff))
    print(res[(res.period=='Full')&(res.horizon==5)].round(3).to_string(index=False))
    print('dates',len(cal),'eligible',good.sum().sum(),'qty coverage',x.loc[x.multiple.notna(),'day'].nunique())


if __name__=='__main__':
    run(Path(sys.argv[1]))
