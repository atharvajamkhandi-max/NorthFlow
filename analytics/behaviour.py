"""Causal setup study. Daily refresh with archived prices and the existing Priority lists."""
import json
import numpy as np
import pandas as pd
from analytics.behaviour_signals import ROOT, history, build
from analytics.watch_performance import COST, DAYS

OUT=ROOT/'behaviour.json'


def strikes(c, h, l, v, rsi, first, top):
    """Pin the original ceiling. The reclaim cannot occur on the failure bar."""
    reclaim=first & False
    strict=first & False
    for age in range(2,11):
        level=top.shift(age)
        initial=first.shift(age,fill_value=False)
        failed=initial & False
        cooling=failed.copy()
        for step in range(1,min(4,age)):
            k=age-step
            broke=c.shift(k)<level
            failed |= broke
            cooling |= broke & (v.shift(k)<v.shift(age)) & (rsi.shift(k)<rsi.shift(age)) & (rsi.shift(k)>=35)
        back=initial & failed & (c.shift()<level) & (c>=level)
        if age>2:
            # No prior upward recross following a failure in this episode.
            crossed=first & False
            for k in range(1,age-1):
                crossed |= (c.shift(k)>=level)&(c.shift(k+1)<level)
            back &= ~crossed
        reclaim |= back
        strict |= back & cooling & (l.shift().rolling(age-1).min()>=level*.93) & (v>v.shift()) & (v>=v.shift().rolling(10).mean()) & (c>=(h+l)/2)
    return reclaim,strict


def benchmark():
    x=pd.read_csv(ROOT/'behaviour_baseline.csv',parse_dates=['day'])
    extra=[]
    for p in sorted((ROOT/'watch_history').glob('????-??-??.json')):
        day=pd.Timestamp(p.stem)
        if day>x.day.max():
            extra.extend((day,r['symbol']) for r in json.loads(p.read_text(encoding='utf8'))['rows'] if r.get('top'))
    return pd.concat([x,pd.DataFrame(extra,columns=x.columns)])


def report():
    bars=history()
    q=pd.read_parquet(ROOT/'quality_scan.parquet').set_index('symbol')
    dates=pd.DatetimeIndex(sorted(bars.date.unique()))
    day=str(dates[-1].date())
    assert set(q._day)=={day}
    sig=build(bars)
    def mat(d,k):
        return d.pivot(index='date',columns='symbol',values=k).reindex(index=dates,columns=q.index)
    c,h,l,v,o=[mat(bars,k) for k in ['close','high','low','volume','open']]
    rsi=mat(sig,'RSI')
    good=(l>0)&(l<=o)&(l<=c)&(h>=c)&(h>=o)&(v>0)
    ret=c.pct_change(fill_method=None)
    liquid=(good.rolling(21).min()==1)&(ret.abs().rolling(20).max()<=.25)&(v.rolling(7).mean()>=40000)&((c*v).rolling(7).mean()>1e7)&(h>l)
    ma=c.rolling(20).mean()
    above=(c>=ma).astype(float).where(liquid)
    breadth=above.mean(axis=1).astype(float)
    adv=ret.where(liquid).median(axis=1).fillna(0)
    efficiency=adv.rolling(10).sum()/adv.abs().rolling(10).sum()
    market=pd.Series(np.select([(breadth>=.6)&(efficiency>.25),(breadth<.4)&(efficiency<-.25),
                               (breadth.shift(5)<.4)&(breadth>=.45),efficiency.abs()<.25],
                              ['Uptrend','Correction','Recovery','Choppy'],'Mixed'),index=dates)
    sector=q.macro_sector.fillna('Unknown')
    def other(values):
        a=values.astype(float).where(liquid,0)
        return a.T.groupby(sector).transform('sum').T-a
    n=other(liquid)
    sb=other(c>=ma)/n.where(n>=5)
    move=c/c.shift(5)-1
    strength=other(move.clip(-.1,.1))/n.where(n>=5)
    hot=(sb>=.60)&(strength>=.02)
    cold=(sb<.40)&(strength<0)
    top=h.shift().rolling(20).max()
    floor=l.shift().rolling(20).min()
    rv=v/v.shift().rolling(20).mean()
    first=liquid&(c>top)&(c.shift()<=top.shift())&(rv>=1.5)
    reclaim,strike=strikes(c,h,l,v,rsi,first,top)
    bounce=(c>c.shift())&(c>=o)&(c>=(h+l)/2)
    support=(l<=floor*1.025)&(c>=floor)&bounce
    setups={'First breakout':first,'Second Strike':strike,'Any reclaim':reclaim,
            'Support reversal':support,'Failed breakdown':support&(l<floor),
            'Channel bounce':support&(top/floor<1.18)&(ma/ma.shift(10)-1).abs().lt(.025),
            'Sector leader':hot&(move>strength)&(c>ma),
            'Sector catch-up':hot&(move<strength-.02)&(move>=-.03)&bounce,
            'Resilient base':(c>ma)&(move>move.where(liquid).median(axis=1).to_numpy()[:,None]+.02)&(top/floor<1.15),
            'Stage two transition':(c>c.rolling(50).mean())&(ma>ma.shift(5))&(ma.shift()<=c.rolling(50).mean().shift())&(ma>c.rolling(50).mean()),
            'RSI range shift':(rsi>=60)&(rsi.shift()<60)&(rsi.shift().rolling(10).min()>=40)&(c>ma)}
    for span in [9,21,50]:
        e=c.ewm(span=span,adjust=False,min_periods=span).mean()
        setups[f'EMA {span} bounce']=(c.shift()>e.shift())&(l<=e)&(c>=e)&bounce
    for label,key in [('Hidden bullish','Hidden Spring'),('RSI Tappa','Tappa Continuation'),('VCP release','Coil Release'),('Three touches','Third-Touch Launch'),('Base-to-Boost','Base-to-Boost'),('RSI reset','North Reset')]:
        setups[label]=mat(sig,key).eq(True)
    # Save event positions only, keeping the price matrices out of the browser.
    frames=[]
    for label,mask in setups.items():
        i,j=np.where(mask&liquid)
        frames.append(pd.DataFrame(dict(name=label,i=i,j=j)))
    events=pd.concat(frames,ignore_index=True)
    i,j=events.i.to_numpy(),events.j.to_numpy()
    events['market']=market.to_numpy()[i]
    events['sector']=sector.to_numpy()[j]
    events['state']=np.select([hot.to_numpy()[i,j],cold.to_numpy()[i,j],sb.isna().to_numpy()[i,j]],['Strong','Weak','Sparse'],'Neutral')
    events['both']=events.market+' / '+events.state
    model=benchmark()
    mi,mj=dates.get_indexer(model.day),c.columns.get_indexer(model.symbol)
    ok=(mi>=0)&(mj>=0)
    mi,mj=mi[ok],mj[ok]
    baselines={}
    for k in DAYS:
        valid=good.rolling(k).min().shift(-k).eq(1)&(h.shift(-1)>l.shift(-1))
        net=(100*(c.shift(-k)/o.shift(-1)-1)-COST).where(valid).to_numpy()
        events[str(k)]=net[i,j]
        baselines[str(k)]=pd.Series(net[mi,mj],index=mi).groupby(level=0).mean()
    baseline=pd.DataFrame(baselines)
    fields=list(baselines)
    rows=[]
    def summarize(subset,scope,key=None):
        keys=([key] if key else [])+['name','i']
        daily=subset.groupby(keys)[fields].mean()
        wins=subset[fields].gt(0).where(subset[fields].notna()).groupby([subset[k] for k in keys]).mean()
        base=baseline.reindex(daily.index.get_level_values('i')).set_axis(daily.index)
        by=list(range(len(keys)-1))
        def agg(z,method='mean'):
            return z.groupby(level=by).agg(method)
        paired=daily.where(base.notna())
        parts=[agg(daily,'count'),agg(daily),100*agg(wins),agg(paired,'count'),agg(paired-base)]
        for idx in parts[0].index:
            label,name=idx if key else ('All',idx)
            rows.append([scope,label,name,*[[None if pd.isna(val) else round(float(val),3) for val in z.loc[idx]] for z in parts]])
    for scope,sub in [('History',events),('Recent',events[events.i>=len(dates)-63])]:
        for key in [None,'market','state','sector','both']:
            summarize(sub,scope+('/'+key if key else ''),key)
    # Mature breakouts only, fixed reference close and level.
    eligible=first & good.rolling(10).min().shift(-10).eq(1)
    failed=(c.rolling(3).min().shift(-3)<top)
    recovered=failed&False
    for k in range(2,11):
        recovered |= (c.rolling(min(3,k-1)).min().shift(-min(3,k-1))<top)&(c.shift(-k)>=top)
    def diagnostics(mask):
        def rate(z,condition=mask):
            return round(100*float((condition&z).to_numpy().sum())/int(condition.to_numpy().sum()),1) if condition.to_numpy().any() else None
        return dict(count=int(mask.to_numpy().sum()),squat=rate(c.shift(-1)<top),failure=rate(failed),
                    reclaim=rate(recovered,mask&failed),follow=rate(c.shift(-5)>c))
    sector_stats={}
    for name,group in sector.groupby(sector):
        block=eligible[group.index]
        def stat(b):
            f=failed.loc[b.index,b.columns]
            count=int(b.to_numpy().sum())
            return [count,round(100*(b&f).to_numpy().sum()/count,1) if count else None]
        sector_stats[name]=[stat(block),stat(block.tail(63))]
    today=events[events.i==len(dates)-1].copy()
    today['symbol']=c.columns.to_numpy()[today.j]
    output=dict(sectors=sector_stats,day=day,start=str(dates[0].date()),sessions=len(dates),market=market.iloc[-1],breadth=round(100*breadth.iloc[-1],1),
                efficiency=round(float(efficiency.iloc[-1]),3),rows=rows,days=DAYS,
                current=today[['symbol','sector','state','name']].values.tolist(),
                history=diagnostics(eligible),recent=diagnostics(eligible.tail(63).reindex(dates,fill_value=False)))
    OUT.with_suffix('.tmp').write_text(json.dumps(output,allow_nan=False,separators=(',',':')),encoding='utf8')
    OUT.with_suffix('.tmp').replace(OUT)
    print(day,len(events),len(today),output['recent'])


if __name__=='__main__':
    report()
