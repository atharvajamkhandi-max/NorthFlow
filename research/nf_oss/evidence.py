"""Aggregate first eligible continuation observations, without symbol-level exports."""
import json
from .evaluate import panel, disjoint
from .paths import REPORT


def evidence():
    x=panel('continuation')
    first=x.loc[disjoint(x,20)].copy()
    bucket=(first.momentum.ge(.10).astype(int)*2+first.volume.ge(1).astype(int))
    rows=[]
    for k,g in first.groupby(bucket):
        a=g[g.mfe.notna()]
        assert k==len(rows) and len(a)>100 and a.t7.count()>0
        rows.append(dict(n=len(a),unresolved=len(g)-len(a),median=a.mfe.median(),
            lower=a.mfe.quantile(.25),upper=a.mfe.quantile(.75),
            hit5=100*a.t5.notna().mean(),hit7=100*a.t7.notna().mean(),
            time7=a.t7.median(),adverse=a.mae.median(),names=a.symbol.nunique()))
    ref=dict(first=str(first.date.min().date()),last=str(first.maturity.max().date()),groups=rows)
    (REPORT/'evidence.json').write_text(json.dumps(ref,indent=2)+'\n')


if __name__=='__main__':
    evidence()
