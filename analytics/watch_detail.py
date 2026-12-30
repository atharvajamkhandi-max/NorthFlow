"""On-demand historical context. Never used for replay selection."""
from pathlib import Path
import numpy as np
import pandas as pd
from analytics.setup_patterns import evaluate, ALL_FAMILIES

DATA=Path(__file__).resolve().parents[1]/'data'


def detail(b, listed):
    b=b.set_index('date').sort_index().tail(252)
    if len(b)<25:
        return {}
    s=evaluate(b,14,listing_date=listed,levels=False)
    c=b.close
    r=c.pct_change(fill_method=None)
    future=100*(c.shift(-5)/b.open.shift(-1)-1)-.30
    future=future.where(b.volume.gt(0).rolling(5).min().shift(-5).eq(1)&
                        b.high.shift(-1).gt(b.low.shift(-1)))
    future.iloc[-6:]=np.nan
    touches=[]
    for n in [9,21,50]:
        e=s[f'EMA {n}']
        hold=(b.low<=e)&(c>=e)&(c.shift()>e.shift())
        z=future[hold].dropna()
        if len(z):
            touches.append(f'{n} EMA {int((z>0).sum())}/{len(z)}')
    prior=b.high.shift().rolling(20).max()
    breaks=c>prior
    failed=breaks.shift(fill_value=False)&(c<prior.shift())
    pivot=(c<c.shift())&(c<c.shift(-1))&(c> s['EMA 50'])
    zone=s.RSI[pivot].dropna()
    width=b.high.rolling(5).max()/b.low.rolling(5).min()-1
    base=width.lt(.06)
    runs=base.groupby((~base).cumsum()).sum()
    typical=runs[runs>0].median()
    info=[f'{len(b)} bars · EMA holds positive after 5 sessions: '+(' · '.join(touches) or 'insufficient history'),
          f'Next-close breakout failures {failed.sum()}/{breaks.iloc[:-1].sum()} · median absolute daily move {100*r.abs().median():.1f}%']
    if len(zone)>=5:
        info.append(f'RSI at higher-trend closing troughs, middle half {zone.quantile(.25):.0f}–{zone.quantile(.75):.0f} ({len(zone)} observations)')
    if pd.notna(typical):
        info.append(f'Median tight run {typical:g} sessions (5-bar range below 6%)')
    # Same-name price path distance, matched windows and outcomes never overlap the query.
    paths=pd.concat([100*(c.shift(j)/c.shift(10)-1) for j in range(10)],axis=1)
    distance=((paths-paths.iloc[-1])**2).mean(axis=1,skipna=False)**.5
    pool=distance[future.notna()&distance.le(2)].iloc[:-16].sort_values()
    hits=[]
    for date in pool.index:
        i=b.index.get_loc(date)
        if all(abs(i-j)>=16 for j in hits):
            hits.append(i)
        if len(hits)==3:
            break
    info.append('Similar 10-session paths · 5D net: '+(' · '.join(f'{b.index[i].date()} {future.iloc[i]:+.1f}%' for i in hits) or 'none within 2 pp RMS'))
    info.append('Historical only · next open to fifth close less 0.30% · overlapping EMA events possible')
    # Plot confirmed pattern dates on the last 45 closes.
    tail=c.tail(45)
    marks=[]
    for i,t in enumerate(tail.index):
        names=[k for k in ALL_FAMILIES if s.at[t,k]]
        if failed.at[t]: names.append('Failed breakout')
        if base.at[t] and not base.shift(fill_value=False).at[t]: names.append('Tight range')
        if names: marks.append([i,str(t.date()),', '.join(names)])
    # Two confirmed rising low pivots, suppressed when a close breaks support.
    pivots=[j for j in range(2,len(tail)-2) if b.low.loc[tail.index[j]] <
            b.low.loc[tail.index[j-2:j+3]].drop(tail.index[j]).min()]
    lows=b.low.tail(len(tail)).to_numpy()
    line=[]
    for a,z in zip(pivots,pivots[1:]):
        if z-a<3 or lows[z]<=lows[a]:
            continue
        slope=(lows[z]-lows[a])/(z-a)
        fitted=lows[a]+slope*np.arange(len(tail)-a)
        if (tail.to_numpy()[a:]>=fitted).all():
            line=[[a,lows[a]],[len(tail)-1,fitted[-1]]]
    lo=min(tail.min(),line[0][1]) if line else tail.min()
    def point(price):
        return round(90-75*(price-lo)/max(float(tail.max()-lo),1e-9))
    zones=[i for i,t in enumerate(tail.index) if base.at[t]]
    return dict(profile=info,path=[point(price) for price in tail],marks=marks,
                line=[[i,point(price)] for i,price in line], zones=zones,
                dates=[str(t.date()) for t in tail.index])


def enrich(board,day):
    if board is None or board.empty:
        return board
    files=sorted((DATA/'chart_history').glob('*.parquet'))
    if not files:
        return board
    names=board.symbol.tolist()
    bars=pd.concat([pd.read_parquet(f,filters=[('symbol','in',names)]) for f in files],ignore_index=True)
    bars=bars[bars.date.le(pd.Timestamp(day))].drop_duplicates(['symbol','date'],keep='last')
    listings=pd.read_csv(DATA/'nse_listings.csv',keep_default_na=False).set_index('symbol').listed
    dates=pd.Index(sorted(bars.date.unique()))
    context={}
    for name,g in bars.groupby('symbol'):
        listed=listings.get(name) or None
        g=g.sort_values('date')
        if listed: g=g[g.date>=pd.Timestamp(listed)]
        if g.empty or g.date.iloc[-1]!=pd.Timestamp(day): continue
        valid=(g.low>0)&(g.volume>0)&(g.high>=g[['open','close']].max(axis=1))&(g.low<=g[['open','close']].min(axis=1))&g.open.notna()&g.close.notna()
        cut=(~valid|g.close.pct_change(fill_method=None).abs().gt(.25)|pd.Series(dates.get_indexer(g.date),index=g.index).diff().gt(1))
        g=g[valid & cut.cumsum().eq(cut.sum())]
        if len(g): context[name]=detail(g,listed)
    from analytics.radar import STORE
    if (DATA/STORE).exists():
        radar=pd.read_parquet(DATA/STORE,columns=['symbol','date','Stage','Risk'])
        radar=radar[radar.symbol.isin(names)&radar.date.le(pd.Timestamp(day))].sort_values('date')
        for name,g in radar.groupby('symbol'):
            if not context.get(name) or g.date.iloc[-1]!=pd.Timestamp(day):
                continue
            stages=g[g.Stage.ne(g.Stage.shift())].tail(4)
            context[name]['profile'].insert(0,'Setup history · '+' → '.join(
                f'{row.date.date()} {row.Stage}' for row in stages.itertuples()))
            risk=g.Risk.iloc[-1]
            if isinstance(risk,str) and risk:
                context[name]['profile'].insert(0,'Radar risk · '+risk)
    return board.assign(context=board.symbol.map(context))
