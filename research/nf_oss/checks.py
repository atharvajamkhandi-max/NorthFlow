"""Descriptive sensitivity checks independent of the locked primary contrasts."""
import numpy as np
import pandas as pd
from .paths import ROOT, SF, KEY, MODELS, read, REPORT
from .evaluate import panel, rankers, emit, select, disjoint, RUN


def checks():
    x=panel("continuation")
    extra=read(SF/"forecasts_continuation/matured.pq",KEY+["liquid","pullback"])
    x=x.merge(extra,on=KEY,validate='one_to_one',how='left')
    assert x.impulse.ge(.05).all() and x.pullback.between(-.15,0).all()
    dates=read(SF/'returns.parquet').index
    for k,h in [('continuation',20),('shadow',5),('sector',5)]:
        a=x if h==20 else panel(k)
        saved=pd.concat([read(f,KEY) for f in (SF/('forecasts_'+k)).glob('????-??.parquet')])
        ready=saved[saved.date<=dates[-1-h]]
        assert not ready.duplicated(KEY).any()
        assert pd.MultiIndex.from_frame(ready).sort_values().equals(
            pd.MultiIndex.from_frame(a[KEY]).sort_values())
    scores=rankers(x)
    x[scores.columns]=scores
    neg=x.mfe.lt(7)
    rows=[]
    medians={}
    breaks=[]
    first=x.index.isin(disjoint(x,20))
    for m in scores:
        p=select(x,m)
        d=p[p.mfe.notna()]
        day=d.groupby('pos').mfe
        medians[m]=day.median()[day.count()==5]
        hits=d.t7.count()
        q=d[d.index.isin(x.index[first])]
        rows.append(dict(model=m,missPct=100*d.mfe.lt(7).mean(),
            falsePositivePct=100*d.mfe.lt(7).sum()/neg.sum(),
            lower7=100*hits/len(p),upper7=100*(hits+len(p)-len(d))/len(p),
            cappedMean=d.mfe.clip(upper=x.mfe.quantile(.99)).mean(),
            commonFirstN=len(q),commonFirstMean=q.mfe.mean(),commonFirstHit7=q.t7.notna().mean()*100))
        for name,g in d.groupby(np.where(d.liquid>=np.log(1e8),'10cr+','under10cr')):
            breaks.append(dict(model=m,turnover=name,n=len(g),mean=g.mfe.mean(),median=g.mfe.median(),hit7=g.t7.notna().mean()*100))
    emit('missing',rows)
    emit('liquidity',breaks)
    full=pd.DataFrame(medians).dropna()
    emit('strict',[dict(model=k,days=len(full),dailyMedian=full[k].mean()) for k in full])
    # Independent official-index control. Use the last five-session gain rank
    # only as a dated baseline. Same five-session target, separate taxonomy.
    g=read(ROOT/'sf03/official.parquet',['date','sector','m5'])
    g=g[g.date.between(x.date.min(),dates.max())].dropna().copy()
    assert not g.duplicated(['date','sector']).any()
    g['pos']=dates.get_indexer(g.date)
    g=g[g.pos>=0].copy()
    g['symbol']=g.sector
    g['current']=g.groupby('pos').m5.rank(pct=True)
    t=g[['pos','sector','current']].rename(columns={'current':'future'})
    t.pos-=5
    a=g.merge(t,on=['pos','sector'],how='left')
    a=a[a.pos<=len(dates)-6]
    rows=[]
    for flag,v in a.groupby(a.current>.75):
        for model,p in [('all',v),('top3',select(v,'current',3))]:
            rows.append(dict(incumbent=flag,model=model,n=len(p),complete=p.future.count(),days=p.date.nunique(),
                        first=p.date.min(),last=p.date.max(),leader5=p.future.dropna().gt(.75).mean()*100))
    emit('official',rows)


if __name__=='__main__':
    checks()
