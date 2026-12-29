"""Offline replay. Supply the cleaned daily panel from the December research lab."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
from analytics.setup_patterns import evaluate, FAMILIES
from analytics.next_session import shortlist


def patterns(b):
    result = pd.Series("",index=b.index)
    for _,g in b.groupby(b.index.to_series().diff().dt.days.gt(10).cumsum()):
        if len(g)<65:
            continue
        s=evaluate(g,14,levels=False)
        c,v,e,r=g.close,g.volume,s["EMA 21"],s.RSI
        quiet=v.shift().rolling(5).median()<.85*v.shift(6).rolling(15).median()
        eff=(c.shift(5)-c.shift(25))/c.diff().abs().shift(5).rolling(20).sum().replace(0,np.nan)
        trend=(c>e)&(e>e.shift(5))
        s["Base-to-Boost"] &= quiet | s["Relative volume"].ge(1.2)
        s["EMA 21 pullback"]=quiet&(c>g.high.shift())&(r>r.shift())&(eff>.2)&(g.low.rolling(4).min()<=e*1.015)&(c>e)
        s["RSI cooldown"]=r.shift().rolling(20).max().ge(70)&r.between(38,48)&~s["North Reset"]
        s["Tight flag"]=quiet&(c.rolling(5).max()<=1.05*c.rolling(5).min())&trend&r.between(50,70)&(c.shift(5)>1.08*c.shift(25))
        valid=(trend|(eff>.12)|(c>1.1*c.shift(63)))&~s["Hidden Bearish"]&g.session.diff(64).eq(64)
        for key in FAMILIES+["EMA 21 pullback","RSI cooldown","Tight flag"]:
            result.loc[g.index[valid&s[key]]]+=key+" + "
    return result.str.rstrip(" + ")


def run(folder):
    d=pd.read_parquet(folder/'panel.parquet')
    dates=pd.DatetimeIndex(sorted(d.date.unique()))
    d['session']=dates.get_indexer(d.date)
    q=pd.read_parquet('data/quality_scan.parquet').set_index('symbol')
    d=d[d.symbol.isin(q.index)].sort_values(['symbol','date'])
    cache=folder/'watch_patterns.parquet'
    if not cache.exists():
        frames={}
        for i,(sym,b) in enumerate(d.groupby('symbol')):
            if i%300==0: print('Patterns',i,flush=True)
            if len(b)>=65 and b.volume.max()>=40000:
                frames[sym]=patterns(b.set_index('date'))
        pd.DataFrame(frames).to_parquet(cache)
    labels=pd.read_parquet(cache).reindex(index=dates,columns=q.index).fillna('')
    def mat(field):
        return d.pivot(index='date',columns='symbol',values=field).reindex(index=dates,columns=q.index)
    c,h,l,v,t=map(mat,['close','high','low','volume','turnover'])
    turnover=t.where(t.gt(0)).fillna(c*v).rolling(7).mean()/1e7
    shares=v.rolling(7).mean()
    good=(c.pct_change(fill_method=None).abs().rolling(20).max()<=.25)&(h>l)&(shares>=40000)&(turnover>1)
    good.to_parquet(folder/'eligible.parquet')
    slices=[g for _,g in d.groupby('date')]
    assert len(slices)==len(dates)
    boards=[]
    for i in range(20,len(dates)):
        if i%60==0:print('Replay',i,flush=True)
        u=q[['industry']].assign(eligible=good.iloc[i],avg_cr=turnover.iloc[i],shares=shares.iloc[i],
                                reason=np.where(labels.iloc[i].ne(''),'Qualified','')).reset_index()
        panel=pd.concat(slices[i-20:i+1],ignore_index=True)
        board=shortlist(panel,u)
        board['pattern']=board.symbol.map(labels.iloc[i])
        board['day']=dates[i]
        board['reported']=board.symbol.map(t.iloc[i-6:i+1].gt(0).all())
        boards.append(board)
    frame=pd.concat(boards,ignore_index=True)
    frame.to_parquet(folder/'watch_replay.parquet')
    print(len(frame),frame.day.nunique(),frame.priority.sum())


if __name__=='__main__':
    run(Path(sys.argv[1]))
