"""Point-in-time feature panel from the existing NorthFlow replay archive."""
from contextlib import closing
import sqlite3
import numpy as np
import pandas as pd
from analytics.two_year import CACHE, W

END = "2026-12-18"
KEY = ["date", "symbol"]
FEATURES = ["r1","r5","rs","vol","fast","slow","br","reclaim","gap","sigma",
            "beta","corr","residual","acceleration","curvature","compression","turn",
            "delivery","change","pressure","missing","breadth","flow","dispersion","sector5"]
DELIVERY = ["delivery","change","pressure","missing","flow"]


def lead_lag(basket, window=120):
    """Ridge forecast from prior peer moves. Exclude the sector's own predictor."""
    residual = basket.sub(basket.median(axis=1),axis=0)
    out = residual.copy()*np.nan
    for i in range(window+1,len(basket)):
        history = residual.iloc[i-window-1:i+1]
        valid = (history.count()>=window*.9) & history.iloc[-1].notna()
        if valid.sum()<3:
            continue
        block = history.loc[:,valid].fillna(0).to_numpy().clip(-8,8)
        x,y = block[:-2],block[1:-1]
        gram = x.T@x
        inverse = np.linalg.inv(gram+np.eye(len(gram))*window)
        weights = inverse@(x.T@y)
        weights -= inverse*(weights.diagonal()/inverse.diagonal())
        out.loc[basket.index[i],valid] = block[-1]@weights
    return out


def build():
    cols = KEY + "close high volume vol rs fast slow br reclaim Liquid Quality".split() + ["EMA gap %"]
    d = pd.read_parquet(CACHE/"clean_features.parquet", columns=cols)
    bench = pd.read_parquet(CACHE/"benchmark.parquet").dropna().sort_index().loc[:END]
    dates = bench.index
    with closing(sqlite3.connect("file:data/market_flow.db?mode=ro",uri=True)) as db:
        sector = pd.read_sql("SELECT symbol,macro_sector FROM stocks WHERE active=1",db).set_index("symbol").macro_sector
    d = d[d.date.isin(dates) & d.symbol.isin(sector.index) & d.volume.gt(0)].copy()
    trades = pd.read_parquet(CACHE/"trades.parquet")
    keys = KEY+["volume","close"]
    trades = trades.drop_duplicates(keys,keep=False)
    d = d.merge(trades[keys+["delivery_percentage"]],how="left",on=keys,validate="one_to_one")
    del trades
    d.sort_values(["symbol","date"],inplace=True,ignore_index=True)
    d["pos"] = dates.get_indexer(d.date)
    d["sector"] = d.symbol.map(sector)
    d["gap"] = d.pop("EMA gap %")
    d["rs"] -= d.date.map(bench["nifty smallcap 250"].pct_change(20)*100)
    d["v32"] = (100*W["breadth_50"]*d.slow + W["relative_strength_20d"]*((d.rs.fillna(0)+15)/30*100).clip(0,100)
                 + 100*W["breadth_20"]*d.fast + W["volume_strength"]*50*d.vol.fillna(1).clip(0,2)).round(1)
    d["technical"] = 40*d.br + 20*d.fast + 20*d.slow + 20*d.vol.ge(2)
    d["delivery"] = d.pop("delivery_percentage")
    d["delivery"] = d.delivery.where(d.delivery.between(0,100))
    d["missing"] = d.delivery.isna().astype(float)
    g = d.groupby("symbol",sort=False)
    lag = lambda n: g.close.shift(n)
    d["r1"] = (d.close/lag(1)-1)*100
    d["r5"] = (d.close/lag(5)-1)*100
    d["acceleration"] = d.r5-g.r5.shift(5)
    d["curvature"] = d.acceleration-g.acceleration.shift(5)
    d["turn"] = np.log(d.volume*d.close)
    d["market"] = d.date.map(bench["nifty 500"].pct_change()*100)
    d["product"] = d.r1*d.market
    d["r2"] = d.r1**2
    d["m2"] = d.market**2
    # All eligible rows below require contiguous history across the full window.
    def mean(k,n=20,minimum=None):
        return g[k].rolling(n,min_periods=minimum or n).mean().droplevel(0)
    a,b = mean("r1"),mean("market")
    cov = mean("product")-a*b
    var = (mean("m2")-b*b).clip(lower=1e-8)
    d["sigma"] = (mean("r2")-a*a).clip(lower=1e-8)**.5
    d["beta"] = cov/var
    d["corr"] = cov/(var**.5*d.sigma)
    d["residual"] = d.r1-d.beta*d.market
    d["compression"] = (mean("r2",5)-mean("r1",5)**2).clip(lower=0)**.5/d.sigma
    d["change"] = mean("delivery",3)-mean("delivery",20,15)
    d["pressure"] = d.change*d.vol.clip(0,5)
    for h in (15,20):
        future = g.high.shift(-h).groupby(d.symbol,sort=False).rolling(h).max().droplevel(0)
        d[f"peak{h}"] = ((future/d.close-1)*100).where(g.pos.shift(-h)-d.pos==h)
    # Downside diagnostic only. This is never used as a ranking feature.
    lows = g.close.shift(-20).groupby(d.symbol,sort=False).rolling(20).min().droplevel(0)
    d["trough"] = ((lows/d.close-1)*100).where(d.peak20.notna())
    del lows, a, b, cov, var, future
    eligible = d.Liquid.eq(True) & d.pos.sub(g.pos.shift(20)).eq(20) & d.date.gt("2024-12-18")
    # Rebalance sector baskets using yesterday's eligible members.
    d["basket"] = d.r1.where(eligible.groupby(d.symbol).shift(fill_value=False) & g.pos.diff().eq(1))
    basket = d.groupby(["date","sector"]).basket.mean().unstack().reindex(dates)
    d = d.loc[eligible].copy()
    del g
    groups = d.groupby(["date","sector"])
    d["breadth"] = groups.fast.transform("mean")
    d["flow"] = groups.change.transform("mean")
    d["dispersion"] = groups.r1.transform("std")
    d["sector5"] = groups.r5.transform("mean")
    s = groups[FEATURES+["v32","technical"]].mean()
    s["members"] = groups.size()
    s = s[s.members>=10].reset_index()
    s["pos"] = dates.get_indexer(s.date)
    s["symbol"] = s.sector
    for h in (15,20):
        levels = (1+basket/100).fillna(1).cumprod()
        highs = levels.where(basket.notna()).iloc[::-1].shift().rolling(h).max().iloc[::-1]
        s[f"peak{h}"] = ((highs/levels-1)*100).to_numpy()[s.pos,basket.columns.get_indexer(s.sector)]
    bottom = levels.where(basket.notna()).iloc[::-1].shift().rolling(20).min().iloc[::-1]
    s["sector_low"] = ((bottom/levels-1)*100).to_numpy()[s.pos,basket.columns.get_indexer(s.sector)]
    keep = ["date","symbol","sector","pos","peak15","peak20","v32","technical"]+FEATURES
    d.loc[d.Quality.fillna("").ne("") | d.reclaim,keep+["Quality","trough"]].to_parquet(CACHE/"math_stock.parquet",index=False)
    # Predict cross-sector transmission from lagged market-neutral returns.
    lead = lead_lag(basket)
    s["spillover"] = lead.to_numpy()[s.pos,basket.columns.get_indexer(s.sector)]
    s[keep+["members","spillover","sector_low"]].to_parquet(CACHE/"math_sector.parquet",index=False)
    print(len(d),len(s),len(dates),dates[-1],flush=True)


if __name__=="__main__":
    build()
