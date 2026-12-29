"""python -m analytics.early_replay PATH_TO_CLEAN_LAB"""
from pathlib import Path
import sys
import json
import sqlite3
import pandas as pd
import numpy as np
from analytics.next_session import shortlist
from analytics.watch_performance import metrics, DAYS, COST
from analytics.watch_report import interval
from analytics.watch_replay import patterns


def run(folder):
    d=pd.read_parquet(folder/'panel.parquet')
    with sqlite3.connect('data/market_flow.db') as con:
        new=pd.read_sql_query("select * from daily_prices where date > ?",con,
                              params=[str(d.date.max().date())],parse_dates=['date'])
    d=pd.concat([d,new],ignore_index=True).sort_values('date')
    dates=pd.DatetimeIndex(sorted(d.date.unique()))
    q=pd.read_parquet('data/quality_scan.parquet').set_index('symbol')
    d=d[d.symbol.isin(q.index)].copy()
    d['session']=dates.get_indexer(d.date)
    labels=pd.read_parquet(folder/'watch_patterns.parquet').reindex(index=dates,columns=q.index).fillna('')
    # Last five sessions cannot enter any five-day test. Recompute new labels if needed.
    extra=dates[(dates>pd.read_parquet(folder/'watch_patterns.parquet').index.max()) & (dates<dates[-1])]
    if '--cached-labels' in sys.argv:
        labels=pd.read_parquet(folder/'early_labels.parquet')
        assert labels.index.equals(dates) and labels.columns.equals(q.index)
    elif len(extra):
        for sym,g in d.groupby('symbol'):
            if len(g)>=65 and g.volume.tail(10).max()>=40000 and g.date.max()>=extra.min():
                labels.loc[extra,sym]=patterns(g.set_index('date')).reindex(extra).fillna('')
    labels.to_parquet(folder/'early_labels.parquet')
    def mat(k):
        return d.pivot(index='date',columns='symbol',values=k).reindex(index=dates,columns=q.index)
    c,h,l,v,t,o=map(mat,['close','high','low','volume','turnover','open'])
    turnover=t.where(t.gt(0)).fillna(c*v).rolling(7).mean()/1e7
    shares=v.rolling(7).mean()
    blocks=[g for _,g in d.groupby('date')]
    boards=[]
    for i in range(20,len(dates)-1):
        if i%100==0: print(i,flush=True)
        u=q[['industry']].assign(eligible=True,avg_cr=turnover.iloc[i],shares=shares.iloc[i],
                                reason=np.where(labels.iloc[i].ne(''),'Qualified','')).reset_index()
        x=shortlist(pd.concat(blocks[i-20:i+1]),u)
        x['day']=dates[i]
        x['old']=x.priority & x.priority.cumsum().le(10)
        x['new']=x.priority & x.quality.where(x.priority).rank(method='first',ascending=False).le(10)
        boards.append(x)
    x=pd.concat(boards,ignore_index=True)
    i,j=dates.get_indexer(x.day),q.index.get_indexer(x.symbol)
    print(dates[0],dates[-1],len(dates),len(x),flush=True)
    groups={'priority':'Priority','old':'Priority top 10','new':'Quality top 10','prime':'Prime','early':'Early development','quiet':'Quiet accumulation','catchup':'Sector catch-up'}
    for regime in ['Broad','Mixed','Weak']:
        x[regime]=x.prime & x.regime.str.startswith(regime)
        groups[regime]='Prime / '+regime
    for n in DAYS:
        ok=(v.gt(0)&c.gt(0)).rolling(n).min().shift(-n).eq(1)&h.shift(-1).gt(l.shift(-1))&o.shift(-1).gt(0)
        x['net']=((c.shift(-n)/o.shift(-1)-1)*100-COST).where(ok).to_numpy()[i,j]
        z=x.set_index('day')
        for k in ['priority','old','new','prime','early','quiet','catchup']:
            print(n,k,metrics(z.loc[z[k],'net']))
        if n==5:
            a,b=[z.loc[z[k],'net'].groupby(level=0).mean() for k in ['new','old']]
            print('paired', (a-b).mean(),interval(a-b))
            for key,g in z[z.prime].groupby(z.loc[z.prime,"regime"].str.split().str[0].to_numpy()):
                print(key,metrics(g.net))
            print('last quarter',[(k,metrics(z.loc[z[k]&(z.index>=dates[3*len(dates)//4]),'net'])) for k in ['priority','prime','old','new']])
        x['net'+str(n)]=x.net
    x.to_parquet(folder/'early_final.parquet')
    z=x.set_index('day')
    summary=dict(start=str(x.day.min().date()),day=str(dates[-1].date()),sessions=x.day.nunique(),
                 groups=[dict(name=name,total=int(x[k].sum()),results={str(n):metrics(z.loc[z[k],'net'+str(n)]) for n in DAYS}) for k,name in groups.items()])
    (folder/'early_summary.json').write_text(json.dumps(summary,indent=2))


if __name__=='__main__':
    run(Path(sys.argv[1]))
