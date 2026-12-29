"""Historical paired comparisons. No post-signal column participates in selection."""
import json
import time
import numpy as np
import pandas as pd
from .paths import SF, REPORT, MODELS, CUTS, ROOT, KEY, read, FILES, digest
from .build import RUN
from .reuse import paired, holm, movement


def emit(name,records):
    df=pd.DataFrame(records)
    df.to_csv(REPORT/(name+'.csv'),index=False,float_format='%.7g')


def panel(k):
    f=RUN/(k+'.parquet')
    assert digest(f)==json.loads(f.with_suffix('.json').read_text())['digest']
    return read(f)


def summary(g):
    d=g[g.mfe.notna()]
    a=dict(n=len(g),complete=len(d),days=g.date.nunique(),names=g.symbol.nunique(),
           mean=d.mfe.mean(),median=d.mfe.median(),q25=d.mfe.quantile(.25),
           q75=d.mfe.quantile(.75),p90=d.mfe.quantile(.90),p95=d.mfe.quantile(.95),
           adverse=d.mae.mean(),medianAdverse=d.mae.median(),end=d.end.mean(),
           hold7=100*d.end.ge(7).mean(),toPeak=d.peakDay.mean(),
           marketN=d.marketExcess.count(),marketExcess=d.marketExcess.mean(),
           sectorN=d.sectorExcess.count(),sectorExcess=d.sectorExcess.mean(),
           before=100*(d.down<d.t7.fillna(np.inf)).mean(),
           sameBar=100*(d.down==d.t7).mean())
    for c in CUTS:
        t=d['t'+str(c)]
        a['hit'+str(c)]=100*t.notna().mean()
        a['time'+str(c)]=t.mean()
    return a


def rankers(x):
    # Only dated, observable inputs. Missing sector preference receives neutral weight.
    m=x.groupby('pos').baseline.rank(pct=True)
    out=x[MODELS].copy()
    for col in ['leadership','emerging','broadening']:
        out['mom_'+col]=.8*m+.2*x[col].fillna(.5)
    out['mom_gap']=.9*m+.1*x.gapUp.astype(float)
    return out


def select(x,k,cap=5):
    return x.sort_values(['pos',k,'symbol'],ascending=[True,False,True]).groupby('pos',sort=False).head(cap)


def disjoint(x,h):
    # Greedy non-overlap per symbol. Missing outcomes still consume their signal slots.
    if h==20:
        return movement(x.assign(detected=x.date))
    keep=[]
    for _,g in x.sort_values('pos').groupby('symbol'):
        free=-1
        for i,t in g.pos.items():
            if t>=free:
                keep.append(i)
                free=t+h
    return keep


def discovery(x,h):
    # One common list of market opportunities per eligible pool.
    hits=x[x.t7.notna()]
    anchors=hits.loc[disjoint(hits,h),['symbol','pos','t7']].copy()
    anchors['touch']=anchors.pos+anchors.t7
    return anchors.sort_values('pos').reset_index(drop=True)


def measure_discovery(anchors,picks):
    left=picks[['pos','symbol']].sort_values('pos')
    first=pd.merge_asof(anchors.rename(columns={'pos':'anchor'}),left,
                        left_on='anchor',right_on='pos',by='symbol',direction='forward')
    lead=(first.touch-first.pos).where(first.pos<first.touch)
    return dict(events=len(first),discovered=lead.count(),recall=100*lead.notna().mean(),
                meanLead=lead.mean(),onAnchor=(first.pos==first.anchor).sum())


def ic(x,m):
    # Cross-sectional Spearman on the full measured universe.
    q=x.loc[x.mfe.notna(),['pos',m,'mfe']]
    ranks=q.groupby('pos')[[m,'mfe']].rank()
    z=ranks-ranks.groupby(q.pos).transform('mean')
    norm=(z**2).groupby(q.pos).sum()
    v=(z[m]*z.mfe).groupby(q.pos).sum()/np.sqrt(norm[m]*norm.mfe)
    return v.mean()


def study(pool):
    x=panel(pool)
    h=20 if pool=='continuation' else 5
    scores=rankers(x)
    x[scores.columns]=scores
    anchors=discovery(x,h)
    anchors.to_parquet(RUN/(pool+'_episodes.parquet'),index=False)
    rows,episodes,segments,buckets,contrasts=[],[],[],[],[]
    daily={}
    ranks={}
    ids=x[KEY+['pos','sector','reference','regime']].copy() if 'regime' in x else x[KEY+['pos','sector','reference']].copy()
    ids['horizon']=h
    for m in (scores.columns if h==20 else MODELS):
        picks=select(x,m).copy()
        assert len(picks)==(7579 if h==20 else 7555)
        picks['rankK']=picks.groupby('pos').cumcount()+1
        ids[m]=picks.rankK.reindex(x.index)
        ranks[m]=picks.index
        valid=picks[picks.mfe.notna()].copy()
        daily[m]=valid.groupby('pos').mfe.median()
        daily_hits=valid.t7.notna().groupby(valid.pos).mean()
        daily_full=valid.groupby('pos').size()
        rows.append(dict(model=m,dailyMedian=daily[m].mean(),IC=ic(x,m),
                         fullDates=daily_full.eq(5).sum(),daily7=daily_hits.mean()*100,
                         **summary(picks),**measure_discovery(anchors,picks)))
        first=picks.index.isin(disjoint(picks,h))
        for phase,v in [('first',picks[first]),('confirmation',picks[~first])]:
            episodes.append(dict(model=m,phase=phase,**summary(v)))
        for key,g in picks.groupby('rankK'):
            buckets.append(dict(model=m,rank=key,**summary(g)))
        for key,values in [('year',picks.date.dt.year),('regime',np.where(picks.market>0,'rising','other')),
                           ('sector',picks.sector),('breadth',np.where(picks.breadth>.5,'above half','other'))]:
            for name,g in picks.groupby(values):
                segments.append(dict(model=m,split=key,group=name,**summary(g)))
    ids.to_parquet(RUN/(pool+'_ranks.parquet'),index=False)
    daily=pd.DataFrame(daily)
    daily.to_csv(RUN/(pool+'_daily.csv'))
    pairs=[('expanding','stockOnly'),('expanding','baseline'),('decay','baseline'),
           ('frozen','baseline'),('stockOnly','baseline')]
    if h==20:
        pairs+=[(m,'baseline') for m in scores if m.startswith('mom_')]
    for m,b in pairs:
        d=daily[m]-daily[b]
        yrs=d.groupby(x.drop_duplicates('pos').set_index('pos').date.dt.year).mean()
        overlap=len(ranks[m].intersection(ranks[b]))
        for block in [10,20,30]:
            stats=paired(d,block)
            stats.pop('mde',None)
            contrasts.append(dict(model=m,ref=b,block=block,overlap=overlap,
                         yearsUp=yrs.gt(0).sum(),years=len(yrs),**stats))
    c=pd.DataFrame(contrasts)
    mask=c.block.eq(20)
    c.loc[mask,'holm']=holm(c.loc[mask,'p'])
    for suffix,v in [('signals',rows),('episodes',episodes),('segments',segments),('ranks',buckets),('paired',c)]:
        emit(pool+'_'+suffix,v)
    if h==20:
        ratings=[]
        for label,g in x.groupby('rating'):
            ratings.append(dict(label=label,**summary(g)))
        emit('reconstructed_ratings',ratings)
        # Same scoring subset and clock for v3.2 comparisons.
        r=x[x.score.notna()].copy()
        r=r[r.groupby('pos').pos.transform('size')>=5]
        emit('matched_ratings',[dict(model=m,start=r.date.min(),last=r.date.max(),IC=ic(r,m),
                             **summary(select(r,m))) for m in MODELS+['score']])
        prior=read(ROOT/'sf04/stocks.parquet',KEY+['event','family'])
        assert prior.event.sum()==7657
        tagged=x.merge(prior[prior.event],on=KEY,validate='one_to_one')
        emit('prior_episodes',[dict(family=k,**summary(g)) for k,g in tagged.groupby('family')])
        emit('confirmed_gap',[dict(confirmed=k,**summary(g)) for k,g in x.groupby('gapUp')])
    print(pool,len(x),len(anchors),len(rows),flush=True)


def leadership():
    x=panel('sector')
    g=read(SF/'groups.parquet',['pos','sector','momentum','breadth'])
    after=g.set_index(['pos','sector'])
    # Current leaders and new leaders are distinct questions.
    nxt=np.full((len(x),5),np.nan)
    for h in range(1,6):
        key=pd.MultiIndex.from_arrays([x.pos+h,x.sector])
        nxt[:,h-1]=after.momentum.reindex(key).values
    x['future']=nxt[:,-1]
    x['advance']=after.breadth.reindex(key).values-x.breadth
    x['time']=np.where(np.isfinite(nxt).all(1)&(nxt>.75).any(1),(nxt>.75).argmax(1)+1,np.nan)
    # Saved SF05 sector marks are cumulative constituent proxies, not intraday highs.
    s=read(SF/'sector_labels.parquet',KEY+['mfe5','mae5','m5'])
    x=x.merge(s,on=KEY,validate='one_to_one',how='left')
    out=[]
    for incumbent,t in x.groupby(x.momentum>.75):
        for m in ['frozen','expanding','decay','baseline','breadth']:
            p=select(t,m,3)
            a=p.future.dropna()
            out.append(dict(incumbent=incumbent,model=m,n=len(p),complete=len(a),
                days=p.date.nunique(),leader5=a.gt(.75).mean()*100,
                daysToLeader=p.time.mean(),breadthUp=p.advance.dropna().gt(0).mean()*100,
                peakClose=p.mfe5.mean()*100,lowClose=p.mae5.mean()*100,
                end=p.m5.mean()*100))
    emit('leadership',out)


if __name__=='__main__':
    t=time.process_time()
    for pool in ['continuation','shadow']:
        study(pool)
    leadership()
    (RUN/'evaluation_inputs.json').write_text(json.dumps(FILES,indent=2))
    print('evaluation CPU seconds',time.process_time()-t)
