"""Diagnostics from the held-out signal dates, stratified by setup family."""
import pandas as pd
from analytics.math_replay import CACHE, NAMES, interval


def summarize():
    last=len(pd.read_parquet(CACHE/"benchmark.parquet").dropna().sort_index().loc[:"2026-12-18"])-21
    stocks=pd.read_parquet(CACHE/"predictions_stock.parquet")
    stocks=stocks[(stocks.date>="2026-07-01") & (stocks.pos<=last)].copy()
    rows=[]
    families=stocks.Quality.fillna("").str.split(" + ",regex=False).explode()
    groups=[("All candidates",stocks),("EMA 20 reclaim",stocks[stocks.reclaim])]
    for name in sorted(set(families)-{""}):
        indices=families[families.eq(name)].index
        groups.append((name,stocks.loc[indices]))
    for name,subset in groups:
        if subset.empty:
            continue
        scores={}
        for model in ["v32","logit_no_delivery","logit","ridge","sigma"]:
            top=subset[subset.groupby("date")[model].rank(method="first",ascending=False)<=5]
            daily=100*top.groupby("date")[NAMES].mean()
            scores[model]=daily.mean(axis=1)
            delta=scores[model]-scores["v32"]
            lo,hi=interval(delta)
            rows.append(dict(setup=name,model=model,days=len(daily),picks=len(top),symbols=top.symbol.nunique(),
                             **daily.mean().to_dict(),mean=scores[model].mean(),lift=delta.mean(),lo=lo,hi=hi,
                             down7=100*top.trough.dropna().le(-7).mean()))
    pd.DataFrame(rows).round(3).to_csv(CACHE/"math_families.csv",index=False)


if __name__=="__main__":
    summarize()
