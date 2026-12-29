"""Reconcile archived next-open observations with the close reference on identical picks."""
import pandas as pd
from .paths import SF, KEY, MODELS, read
from .evaluate import panel, emit, select


def run():
    x=panel('continuation')
    prev=read(SF/'forecasts_continuation/matured.pq',KEY+['mfe','hit'])
    a=x.merge(prev.rename(columns={'mfe':'old'}),on=KEY,validate='one_to_one')
    rows=[]
    for m in MODELS:
        p=select(a,m)
        both=p[p.old.notna()&p.mfe.notna()]
        old=p[p.old.notna()]
        rows.append(dict(model=m,n=len(p),oldN=len(old),oldMean=100*old.old.mean(),
                     oldHit7=100*old.old.ge(.07).mean(),oldOnly=p.mfe.isna().mul(p.old.notna()).sum(),
                     closeOnly=p.old.isna().mul(p.mfe.notna()).sum(),paired=len(both),
                     beforeMean=100*both.old.mean(),afterMean=both.mfe.mean(),
                     before7=100*both.old.ge(.07).mean(),after7=100*both.t7.notna().mean()))
    emit('clock',rows)


if __name__=='__main__':
    run()
