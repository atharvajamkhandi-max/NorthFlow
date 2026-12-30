"""Build compact causal pattern history for the behaviour study."""
from pathlib import Path
import pandas as pd
from analytics.setup_patterns import evaluate, FAMILIES

ROOT=Path(__file__).resolve().parents[1]/'data'
STORE=ROOT/'behaviour_patterns.parquet'


def history():
    bars=pd.concat([pd.read_parquet(f) for f in sorted((ROOT/'chart_history').glob('*.parquet'))])
    totals=bars.groupby('date').volume.sum()
    duplicate=totals.index[totals.diff().eq(0)]
    print("Repeated volume totals",duplicate.tolist(),flush=True)
    bars=bars[~bars.date.isin(duplicate)].sort_values('date')
    return bars


def build(bars,refresh=False):
    old=pd.read_parquet(STORE) if STORE.exists() and not refresh else None
    names=set(pd.read_parquet(ROOT/'quality_scan.parquet').symbol)
    dates=pd.Index(sorted(bars.date.unique()))
    after=old.date.max() if old is not None else pd.Timestamp.min
    if after>=dates[-1]:
        return old
    records=[]
    for name,g in bars[bars.symbol.isin(names)].groupby('symbol'):
        if g.date.max()<=after or g.volume.max()<40000: continue
        b=g.set_index('date').sort_index()
        valid=(b.low>0)&(b.volume>0)&(b.high>=b[['open','close']].max(axis=1))&(b.low<=b[['open','close']].min(axis=1))&b.open.notna()&b.close.notna()
        b=b[valid]
        gaps=pd.Series(dates.get_indexer(b.index),index=b.index).diff().ne(1)|b.close.pct_change(fill_method=None).abs().gt(.25)
        for _,part in b.groupby(gaps.cumsum()):
            if len(part)<21 or part.index[-1]<=after: continue
            study=evaluate(part,14,levels=False,latest_only=after>=dates[-2])
            z=study.loc[study.index>after,FAMILIES+['RSI']].copy()
            z['symbol']=name
            records.append(z.reset_index())
    out=pd.concat(([old] if old is not None else [])+records,ignore_index=True)
    out.to_parquet(STORE,index=False)
    return out


if __name__=='__main__':
    build(history(),refresh=True)
