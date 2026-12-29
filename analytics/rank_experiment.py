"""Offline only. python -m analytics.rank_experiment PATH_TO_LAB"""
import sys
from pathlib import Path
import sqlite3
import pandas as pd
import numpy as np
from analytics.watch_report import interval


def run(folder):
    x=pd.read_parquet(folder/'early_final.parquet').reset_index(drop=True)
    d=pd.read_parquet(folder/'panel.parquet')
    with sqlite3.connect('file:data/market_flow.db?mode=ro',uri=True) as db:
        newer=pd.read_sql_query("SELECT * FROM daily_prices WHERE date>?",db,params=[str(d.date.max().date())],parse_dates=['date'])
    d=pd.concat([d,newer],ignore_index=True)
    def matrix(field):
        return d.pivot(index='date',columns='symbol',values=field).sort_index()
    c=matrix('close')
    i,j=c.index.get_indexer(x.day),c.columns.get_indexer(x.symbol)
    assert min(i)>=0 and min(j)>=0
    def at(frame):
        return frame.to_numpy()[i,j]
    r=c.pct_change(fill_method=None)
    x['risk']=at(r.rolling(20).std())
    x['lower_risk']=-x.risk
    x['reversal']=-x.move
    x['momentum']=at(c.shift(5)/c.shift(63)-1)
    # Exclude large discontinuities and incomplete histories before ranking.
    x['clean_mom']=x.momentum.where(at(r.abs().rolling(63).max())<=.25)
    x['turnover']=at((c*matrix('volume')).rolling(7).mean())
    x['price']=at(c)
    x['range']=at(((matrix('high')-matrix('low'))/c).rolling(10).mean())
    x['close_location']=at((c-matrix('low'))/(matrix('high')-matrix('low')))
    x['gap_next']=at(matrix('open').shift(-1)/c-1)*100
    v=matrix('volume')
    liq=(v.rolling(7).mean()>=40000)&((c*v).rolling(7).mean()>1e7)&(r.abs().rolling(20).max()<=.25)
    op=matrix('open').shift(-1)
    fillable=op.gt(0)&matrix('high').shift(-1).gt(matrix('low').shift(-1))
    days=np.sort(x.day.unique())
    fields='risk momentum turnover price range close_location gap move peer breadth multiple delivery_pct change1 quality points near qualified tight surge dry higher coil reset held failed'.split()
    # Date-wise ranks limit outlier influence. Missing observations get neutral rank.
    f=x.groupby('day')[fields].rank(pct=True).fillna(.5)
    f=f-f.groupby(x.day).transform('mean')
    broad=x.regime.str.startswith('Broad').to_numpy()
    weak=x.regime.str.startswith('Weak').to_numpy()
    X=f.to_numpy()
    X=np.column_stack([X,X*broad[:,None],X*weak[:,None]])
    out=[]
    for h in [5,20]:
        net=x['net'+str(h)]
        target=net.clip(-15,15)
        y=(target-target.groupby(x.day).transform('mean')).to_numpy()
        pred=np.full(len(x),np.nan)
        for start in range(250,len(days),21):
            cut=c.index.get_loc(days[start])
            train=(i+h<cut)&np.isfinite(y)
            test=(i>=cut)&(i<cut+21)
            a=X[train]
            beta=np.linalg.solve(a.T@a+500*np.eye(a.shape[1]),a.T@y[train])
            pred[test]=X[test]@beta
        x['ridge']=pred
        jumps=at(r.abs().rolling(h).max().shift(-h))>.25
        rules={'old':x.old,'quality':x.new,'quiet':x.quiet}
        for col in ['lower_risk','reversal','momentum','ridge']:
            for tag,mask in [('priority',x.priority),('all',x.priority|x.near|x.lag|x.surge|x.early|x.quiet|x.catchup)]:
                rules[tag+'_'+col]=x[col].where(mask).groupby(x.day).rank(ascending=False,method='first').le(10)
        valid=x.clean_mom.notna() & ~x.failed & x.stage.ne('Extended')
        rules['unextended']=x.clean_mom.where(valid).groupby(x.day).rank(ascending=False,method='first').le(10)
        for key in ['unextended','all_momentum']:
            realized=net[rules[key]].groupby(x.day).mean().reindex(c.index)
            baseline=net[x.old].groupby(x.day).mean().reindex(c.index)
            # Last fully matured 63-date window with a one-session embargo.
            history=realized.shift(h+1).rolling(63,min_periods=50).mean()
            advantage=(realized-baseline).shift(h+1).rolling(63,min_periods=50).mean()
            active=x.day.map((history>0)&(advantage>0))
            rules[key+'_gate']=rules[key]&active
            rules[key+'_switch']=(rules[key]&active)|(x.old&~active)
        bench=(100*(c.shift(-h)/op-1)-.30).where(liq&fillable&v.rolling(h).min().shift(-h).gt(0)).mean(axis=1)
        for period,left,right in [('full',0,len(days)),('initial',100,250-h),('middle',250,480-h),('late',480,len(days))]:
            window=x.day.isin(days[left:right])
            daily=lambda v,m:v[window&m].groupby(x.day).mean()
            base=daily(net,x.old)
            for name,mask in rules.items():
                a=daily(net,mask)
                if 'ridge' in name and period in ['initial','full']: continue
                matched=bench.reindex(a.dropna().index)
                diff=(a-base).dropna()
                lo,hi=interval(diff)
                out.append(dict(h=h,period=period,rule=name,dates=a.count(),benchmark=matched.mean(),paired_old=base.reindex(matched.index).mean(),calendar_net=a.fillna(0).sum()/base.count(),net=a.mean(),
                    positive=100*daily(net.gt(0).where(net.notna()),mask).mean(),
                    delta=diff.mean(),low=lo,high=hi,clean=daily(net.mask(jumps),mask).mean(),
                    trimmed=daily(net.clip(-15,15),mask).mean(),gap=daily(x.gap_next.where(net.notna()),mask).mean(),
                    tail=100*daily(net.lt(-5).where(net.notna()),mask).mean()))
    result=pd.DataFrame(out).round(3)
    result.to_csv(folder/'rank_comparison.csv',index=False)
    print(result.to_string(index=False))


if __name__=='__main__':
    run(Path(sys.argv[1]))
