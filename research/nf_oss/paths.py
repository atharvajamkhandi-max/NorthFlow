"""Selective relabeling of existing forecast rows at observable EOD close."""
import hashlib
import os
import json
import time
from pathlib import Path
import numpy as np
import pandas as pd
from .audit import rating, HERE

ROOT=Path(os.environ['NORTHFLOW_REPLAY_DIR']).resolve()
SF=ROOT/'sf05'
OUT=ROOT/'nf_oss'
REPORT=HERE/'results'
PILOT=['2021-06','2023-06','2025-06']
KEY=['date','symbol']
MODELS=['frozen','stockOnly','expanding','decay','baseline']
CUTS=[5,7,10,15,20]
FILES={}


def digest(f):
    f=Path(f)
    key=str(f.relative_to(ROOT)) if f.is_relative_to(ROOT) else f.name
    if key not in FILES:
        with f.open('rb') as fd:
            FILES[key]=hashlib.file_digest(fd,'sha256').hexdigest()
    return FILES[key]


def read(f,cols=None):
    digest(f)
    return pd.read_parquet(f,columns=cols)


def forecasts(pool,dates,pilot=False):
    folder=SF/('forecasts_'+pool)
    cols=KEY+['pos','sector','momentum','breadth','market','baseline','maturity','entry']
    models=[m for m in MODELS[:-1] if pool!='sector' or m!='stockOnly']
    if pool!='sector':
        cols+=['volume','impulse','tight']
    x=read(folder/'matured.pq',cols+models)
    assert not x.duplicated(KEY).any() and x[models+['baseline']].notna().all().all()
    assert x.baseline.eq(x.momentum).all()
    if pilot:
        x=x[x.date.dt.strftime('%Y-%m').isin(PILOT)].copy()
    h=20 if pool=='continuation' else 5
    assert (x.date==dates[x.pos]).all() and (x.entry==dates[x.pos+1]).all()
    assert (x.maturity==dates[x.pos+h]).all()
    digest(folder/'folds.csv')
    fits=pd.read_csv(folder/'folds.csv')
    for month,group in x.groupby(x.date.dt.strftime('%Y-%m')):
        f=fits[(fits.fold==month)&fits.model.isin(models)]
        assert set(f.model)==set(models) and f.version.eq('SF05.1').all()
        last=dates.get_indexer(pd.to_datetime(f.trainingEnd))
        ready=dates.get_indexer(pd.to_datetime(f.maturedThrough))
        assert (last>=0).all() and (ready==last+h).all() and (ready+3<=group.pos.min()).all()
        saved=read(folder/(month+'.parquet'),KEY+models).set_index(KEY)
        pd.testing.assert_frame_equal(group.set_index(KEY)[models],saved.loc[group.set_index(KEY).index],
                                      check_dtype=False, check_exact=True)
    return x.reset_index(drop=True)


def first(flag):
    return np.where(flag.any(axis=1),flag.argmax(axis=1)+1,np.nan)


def metrics(hi,lo,last,ok):
    """Arrays in percent. Ties retain unknown within-session ordering."""
    mask=lambda a:np.where(ok,a,np.nan)
    out=dict(mfe=mask(hi.max(1)),mae=mask(lo.min(1)),end=mask(last),
             peakDay=mask(hi.argmax(1)+1),down=mask(first(lo<=-5+1e-9)))
    for v in CUTS:
        out['t'+str(v)]=mask(first(hi>=v-1e-9))
    return out


def measure(close,high,low,factor,good):
    # First column is the signal bar. An action on the next day must count.
    mult=np.cumprod(factor[:,1:],axis=1)/close[:,0:1]
    return metrics((high[:,1:]*mult-1)*100,(low[:,1:]*mult-1)*100,
                   (close[:,-1]*mult[:,-1]-1)*100,good.all(axis=1))


def rolling(x,dates,h,sector_returns):
    """One yearly partition at a time. Share a compact integer index across all fields."""
    year=int(x.date.dt.year.iloc[0])
    use=dates[max(0,x.pos.min()-199):x.pos.max()+h+1]
    cols='date symbol open high low close volume factor breaks'.split()
    names=pd.Index(x.symbol.unique())
    parts=[]
    for y in use.year.unique():
        q=read(SF/f'raw{y}.parquet',cols)
        parts.append(q[q.date.isin(use)&q.symbol.isin(names)])
    p=pd.concat(parts,ignore_index=True)
    assert not p.duplicated(KEY).any()
    ix=np.full((len(names),len(use)+201),-1,dtype='int32')
    ix[names.get_indexer(p.symbol),use.get_indexer(p.date)+200]=np.arange(len(p))
    at=use.get_indexer(x.date)+200
    row=names.get_indexer(x.symbol)
    def get(k,j):
        return p[k].to_numpy()[j]
    jj=ix[row[:,None],at[:,None]+np.arange(h+1)]
    clean=(jj>=0)&~get('breaks',jj)&(get('close',jj)>0)&(get('factor',jj)>0)
    assert (jj[:,0]>=0).all()
    x=x.copy()
    x['reference']=get('close',jj[:,0])
    x=x.assign(**measure(*[get(k,jj) for k in ['close','high','low','factor']],clean))
    # Independent arithmetic check against saved next-open excursions on compatible paths.
    if h==20:
        labels=read(SF/f'labels{year}.parquet',KEY+['gapOpen','mfe20','mae20'])
        old=x[KEY].merge(labels,how='left',on=KEY,validate='one_to_one').set_axis(x.index)
        for k in ['mfe','mae']:
            alt=((1+old[k+'20'])*(1+old.gapOpen)-1)*100
            valid=x[k].notna()&alt.notna()
            assert valid.mean()>.9 and np.allclose(x.loc[valid,k],alt[valid],atol=.0002,rtol=1e-5)
    # Resolve just two prior bars for the delayed gap pattern.
    j=ix[row[:,None],at[:,None]+np.arange(-2,1)]
    x['gapUp']=((j>=0)&~get('breaks',j)).all(1)&(
        get('low',j[:,2])*get('factor',j[:,2])*get('factor',j[:,1])>get('high',j[:,0])
    )&(get('close',j[:,1])>get('open',j[:,1]))
    b=read(ROOT/'benchmark.parquet').reindex(dates)
    def ret(k,start,end):
        z=b[k].to_numpy()
        return (z[x.pos.to_numpy()+end]/z[x.pos.to_numpy()+start]-1)*100
    x['marketExcess']=x.end-ret('nifty 500',0,h)
    sector=sector_returns.columns.get_indexer(x.sector)
    assert (sector>=0).all()
    sr=sector_returns.to_numpy()[x.pos.to_numpy()[:,None]+np.arange(1,h+1),sector[:,None]]
    x['sectorExcess']=x.end-(np.prod(1+sr,axis=1)-1)*100
    bench=ret('nifty smallcap 250',-20,0)
    x['rating']='Unknown'
    x['score']=np.nan
    # Only reconstruct for dates with a dated comparator and a full 200-bar warmup.
    for start in range(0,len(x),4000):
        a=np.arange(start,min(start+4000,len(x)))
        a=a[np.isfinite(bench[a])]
        if not len(a):continue
        j=ix[row[a,None],at[a,None]+np.arange(-199,1)]
        f=get('factor',j).cumprod(axis=1)
        cl=get('close',j)*f
        vol=get('volume',j)/f
        avg=vol[:,-21:-1].mean(1)
        ok=((j>=0)&~get('breaks',j)).all(1)&(avg>0)
        def above(n):
            # adjust=False EMA weights on the continuous path
            d=1-2/(n+1)
            w=(1-d)*d**np.arange(199,-1,-1)
            w[0]=d**199
            return (cl[:,-1]>cl@w).astype(int)
        r=rating(pd.DataFrame(dict(above_20ema=above(20),above_50ema=above(50),
            volume_ratio=vol[:,-1]/np.where(avg>0,avg,np.nan),
            rs_20d=(cl[:,-1]/cl[:,-21]-1)*100-bench[a],
            return_5d=(cl[:,-1]/cl[:,-6]-1)*100)))
        x.loc[x.index[a[ok]],['score','rating']]=r.loc[ok,['score','rating']].values
    return x


def get_panel(pool,pilot=False):
    sector=read(SF/'returns.parquet')
    d=sector.index
    assert len(d)==4177 and d.is_unique and d.is_monotonic_increasing
    x=forecasts(pool,d,pilot)
    if pool=='sector':
        return x
    groups=read(SF/'groups.parquet',['pos','sector','emerging','broadening','momentum'])
    x=x.merge(groups.rename(columns={'momentum':'leadership'}),how='left',
              on=['pos','sector'],validate='many_to_one')
    return pd.concat([rolling(g,d,20 if pool=='continuation' else 5,sector)
                      for _,g in x.groupby(x.date.dt.year)],ignore_index=True)


if __name__=='__main__':
    t=time.process_time()
    x=get_panel('continuation',True)
    assert x.mfe.notna().mean()>.9
    REPORT.mkdir(exist_ok=True)
    info=x.groupby(x.date.dt.to_period('M')).agg(days=('date','nunique'),rows=('date','size'),
        complete=('mfe','count'),risingShare=('market',lambda s:s.gt(0).mean()))
    for model in ['expanding','stockOnly']:
        picks=x.sort_values(['pos',model,'symbol'],ascending=[True,False,True]).groupby('pos').head(5)
        info[model]=picks.groupby([picks.date.dt.to_period('M'),'date']).mfe.median().groupby(level=0).mean()
    print(info,time.process_time()-t,flush=True)
    info.to_csv(REPORT/'pilot.csv')
    OUT.mkdir(exist_ok=True)
    (OUT/'pilot_inputs.json').write_text(json.dumps(FILES,indent=2))
