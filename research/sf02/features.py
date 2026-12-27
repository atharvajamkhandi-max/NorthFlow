"""Causal SF02 feature panel. All shifts use a common trading calendar."""

import numpy as np
import pandas as pd
from .sources import CACHE, D, OUT
from research.sector_first.engine import W, ret

GROUPS = {
    "Banking": "BANKS",
    "Financials": "FINANCE|CAPITAL MARKETS|FINANCIAL TECHNOLOGY (FINTECH)|INSURANCE",
    "Transport equipment": "AUTOMOBILES|AUTO COMPONENTS|AGRICULTURAL, COMMERCIAL & CONSTRUCTION VEHICLES",
    "Chemicals": "CHEMICALS & PETROCHEMICALS|FERTILIZERS & AGROCHEMICALS",
    "Consumer staples": "AGRICULTURAL FOOD & OTHER PRODUCTS|FOOD PRODUCTS|HOUSEHOLD PRODUCTS|BEVERAGES|CIGARETTES & TOBACCO PRODUCTS|DIVERSIFIED FMCG|PERSONAL PRODUCTS",
    "Consumer discretionary": "CONSUMER DURABLES|RETAILING|LEISURE SERVICES|TEXTILES & APPARELS|OTHER CONSUMER SERVICES|ENTERTAINMENT",
    "Construction": "CONSTRUCTION|CEMENT & CEMENT PRODUCTS",
    "Real estate": "REALTY",
    "Industrials": "INDUSTRIAL PRODUCTS|INDUSTRIAL MANUFACTURING|AEROSPACE & DEFENSE|ELECTRICAL EQUIPMENT",
    "Energy": "OIL|GAS|CONSUMABLE FUELS|PETROLEUM PRODUCTS",
    "Power": "POWER",
    "Health": "PHARMACEUTICALS & BIOTECHNOLOGY|HEALTHCARE SERVICES|HEALTHCARE EQUIPMENT & SUPPLIES",
    "Materials": "FERROUS METALS|NON - FERROUS METALS|DIVERSIFIED METALS|MINERALS & MINING|METALS & MINERALS TRADING",
    "Technology": "IT - SOFTWARE|IT - SERVICES|IT - HARDWARE",
    "Telecom": "TELECOM - SERVICES|TELECOM - EQUIPMENT & ACCESSORIES",
    "Transport": "TRANSPORT SERVICES|TRANSPORT INFRASTRUCTURE",
}
MAP = {item: k for k, v in GROUPS.items() for item in v.split("|")}


def rank(x):
    return (x.rank(axis=1) - 1).div(x.count(axis=1).sub(1).replace(0, np.nan), axis=0)


def lead(x, n):
    return x.shift(-n)


def future(x, n, fn):
    return getattr(x.rolling(n), fn)().shift(-n)


def kalman(x):
    # Local linear trend with fixed, untuned state variance.
    F = np.array([[1.0, 1.0], [0.0, 1.0]])
    state = np.zeros((2, x.shape[1]))
    V = np.eye(2)
    slopes = []
    for row in x.ffill().fillna(0).to_numpy():
        V = F @ V @ F.T + np.diag([0.01, 0.001])
        K = V[:, 0] / (V[0, 0] + 1)
        state = F @ state
        state += np.outer(K, row - state[0])
        V -= np.outer(K, V[0])
        slopes.append(state[1].copy())
    return pd.DataFrame(slopes, index=x.index, columns=x.columns).where(x.notna())


def sector_table(a):
    def pivot(k):
        return a[k].unstack()

    sr = pivot("sr").where(pivot("n") >= 5)
    market = sr.mean(axis=1)
    level = (1 + sr.fillna(0)).cumprod().where(sr.notna())
    rel = np.log(level).sub(np.log1p(market).cumsum(), axis=0)
    beta = sr.rolling(60).cov(market).div(market.rolling(60).var(), axis=0)
    alpha = sr.rolling(60).mean() - beta.mul(market.rolling(60).mean(), axis=0)
    residual = sr - alpha.shift() - beta.shift().mul(market, axis=0)
    downside = (
        sr.sub(market, axis=0)
        .where(market.lt(0), axis=0)
        .rolling(40, min_periods=6)
        .mean()
    )
    m20 = ret(level, 20).where(sr.rolling(20).count() == 20)
    strength = rank(m20)
    breadth = pivot("breadth")
    share = pivot("tv").div(pivot("tv").sum(axis=1), axis=0)
    part = share / share.shift().rolling(20).mean()
    z = rel.diff().div(rel.diff().shift().rolling(40).std())
    drift = (z - 0.25).fillna(0).cumsum()
    slope = kalman(rel)
    rm = residual.rolling(10).sum()
    diffusion = rank(breadth.diff(5)) + rank(-pivot("hhi").diff(5))
    accel = rank(strength.diff(5).diff(5))
    feats = {
        "mom20": strength,
        "mom5": rank(ret(level, 5)),
        "accel": accel,
        "breadth": breadth,
        "diffusion": diffusion / 2,
        "participation": rank(part),
        "resilience": rank(downside),
        "residual": rank(rm),
        "kalman": rank(slope.diff(5)),
        "cusum": rank(drift - drift.cummin()),
        "persistence": (strength > 0.75).rolling(20).mean(),
        "concentration": pivot("hhi"),
        "ema": rank(rel.diff().ewm(span=10).mean()),
        "positive": pivot("positive"),
        "thrust": pivot("positive").ewm(span=10).mean(),
        "volumeBreadth": pivot("volumeBreadth"),
        "breakouts": pivot("breakouts"),
        "dispersion": pivot("dispersion"),
        "deliveryFlow": pivot("deliv") / pivot("qty"),
    }
    for n in [1, 2, 3, 5, 10]:
        feats["velocity" + str(n)] = strength.diff(n) / n
    feats["strength"] = (
        0.25 * rank(rel.diff(20))
        + 0.20 * strength
        + 0.2 * rank(breadth)
        + 0.15 * rank(rm)
        + 0.1 * rank(part)
        + 0.1 * rank(downside)
    )
    feats["emerging"] = (
        0.25 * accel
        + 0.20 * rank(rel.diff(5).diff(5))
        + 0.2 * rank(breadth.diff(5))
        + 0.15 * rank(part.diff(5))
        + 0.1 * rank(rm.diff(5))
        + 0.1 * feats["kalman"]
    )
    for n in [1, 2, 3, 4, 5, 7, 10, 15, 20]:
        feats["forward" + str(n)] = (
            ret(level, n).shift(-n).where(future(sr, n, "count") == n)
        )
    feats["leader20"] = rank(feats["forward20"])
    feats["current"] = m20
    sec = pd.concat(
        {k: v.where(sr.notna()).stack() for k, v in feats.items()}, axis=1
    ).reset_index()
    return sec.dropna(subset=["strength", "emerging", "current"])


def build():
    p = pd.read_parquet(D / "bars.parquet")
    p = p[p.symbol.isin(p.loc[p.industry.notna(), "symbol"])].copy()
    p["sector"] = p.industry.map(MAP)
    from functools import lru_cache

    @lru_cache(None)
    def wide(k):
        return p.pivot(index="date", columns="symbol", values=k).sort_index()

    c, o, h, l, v = [wide(k) for k in ["close", "open", "high", "low", "volume_adj"]]
    cash = wide("cash_index")
    breaks = wide("breaks").ne(False).astype(float)
    # A fresh history is required after a gap or any unresolved corporate action.
    clean = breaks.rolling(60).sum().eq(0)
    r = wide("adjusted").where(breaks.eq(0))
    tv = wide("turn")
    liq = tv.rolling(20).mean()
    mask = (
        clean
        & (liq >= 1e7)
        & (c / wide("shares") >= 10)
        & wide("series").eq("EQ")
        & wide("sector").notna()
    )
    ii, jj = np.where(mask.to_numpy())
    d = pd.DataFrame({"date": c.index[ii], "symbol": c.columns[jj], "pos": ii})

    def add(k, x):
        d[k] = x.to_numpy()[ii, jj]

    for k in [
        "sector",
        "industry",
        "confirmed",
        "agree",
        "trades",
        "turn",
        "delivery_percentage",
        "volume",
    ]:
        add(k, wide(k))
    add("r", r)
    add("liquidity", np.log(liq))
    fast = c > c.ewm(span=20, adjust=False).mean()
    add("fast", fast)
    add("slow", c > c.ewm(span=50, adjust=False).mean())
    relvol = v / v.shift().rolling(20).mean()
    add("vol", relvol)
    add("spa", relvol.diff(3))
    add("reclaim", fast & ~fast.shift(1, fill_value=False))
    add("br", c > h.shift().rolling(20).max())
    add("drop", c.shift(3) / h.shift(3).rolling(45).max() - 1)
    add("recovery", ret(c, 3))
    add("impulse", ret(c, 20).shift(3))
    add("pullback", c / h.rolling(23).max() - 1)
    add(
        "retention",
        (c - l.shift(23))
        / (h.shift(3).rolling(20).max() - l.shift(23)).replace(0, np.nan),
    )
    for n in [2, 3, 4, 5, 7, 10, 15]:
        add("range" + str(n), (h.rolling(n).max() - l.rolling(n).min()) / c)
    for n in [2, 3, 5, 7, 10, 15, 30]:
        add("prior" + str(n), ret(c, n).shift(3))
    add("dry", v.rolling(3).mean() / v.shift(3).rolling(20).mean())
    add("higherLow", l.rolling(3).min() / l.shift(3).rolling(5).min() - 1)
    add("atr", (h - l).rolling(3).mean() / (h - l).rolling(20).mean())
    add("wick", (h - np.maximum(c, o)) / (h - l))
    add("clv", ((2 * c - h - l) / (h - l)).rolling(3).mean())
    add(
        "downside", r.clip(upper=0).rolling(5).std() / r.clip(upper=0).rolling(20).std()
    )
    add("pressure", (v * np.sign(c - o)).rolling(5).sum() / v.rolling(5).sum())
    add("efficiency", c.diff(10).abs() / c.diff().abs().rolling(10).sum())
    add("speed", np.log(c).diff(5) / 5 - np.log(c).diff(20) / 20)
    add("illiquid", (r.abs() / tv).rolling(20).mean() * 1e8)
    add("volatility", r.rolling(20).std())
    hl = np.log(h / l) ** 2
    rs = np.log(h / o) * np.log(h / c) + np.log(l / o) * np.log(l / c)
    add("parkinson", hl.rolling(20).mean() / (4 * np.log(2)))
    add("gk", (0.5 * hl - (2 * np.log(2) - 1) * np.log(c / o) ** 2).rolling(20).mean())
    add("rsvol", rs.rolling(20).mean())
    add(
        "yz",
        np.log(o / c.shift()).rolling(20).var()
        + 0.14 * np.log(c / o).rolling(20).var()
        + 0.86 * rs.rolling(20).mean(),
    )
    add("ewma", r.pow(2).ewm(alpha=0.06, adjust=False).mean())
    add("mom20", ret(c, 20))
    bench = pd.read_parquet(CACHE / "benchmark.parquet")[
        "nifty smallcap 250"
    ].pct_change(20, fill_method=None)
    d["v32"] = 100 * (
        W["breadth_50"] * d.slow
        + W["relative_strength_20d"]
        * ((100 * (d.mom20 - d.date.map(bench)) + 15) / 30).clip(0, 1)
        + W["breadth_20"] * d.fast
        + W["volume_strength"] * (d.vol / 2).clip(0, 1)
    )
    d["qty"] = d.volume.where(d.delivery_percentage.notna())
    d["deliv"] = d.qty * d.delivery_percentage / 100
    d["up"] = d.r.gt(0)
    d["vb"] = d.vol.gt(1)
    d["gain"] = d.r.clip(lower=0)
    d["squared"] = d.gain**2
    g = d.groupby(["date", "sector"])
    a = g.agg(
        n=("r", "size"),
        sr=("r", "mean"),
        breadth=("fast", "mean"),
        tv=("turn", "sum"),
        positive=("up", "mean"),
        breakouts=("br", "mean"),
        volumeBreadth=("vb", "mean"),
        gain=("gain", "sum"),
        squared=("squared", "sum"),
        dispersion=("r", "std"),
        qty=("qty", "sum"),
        deliv=("deliv", "sum"),
    )
    a["hhi"] = a.squared / a.gain.pow(2).replace(0, np.nan)
    # Investable sector measurement uses yesterday's known group and liquidity.
    # Missing quotes are not marked flat. Count coverage explicitly.
    prior = wide("sector").where(mask).shift()
    prior_returns = r.where(prior.notna()).stack().rename("move").to_frame()
    prior_returns["sector"] = prior.stack().reindex(prior_returns.index)
    perf = prior_returns.groupby(["date", "sector"]).move.agg(["mean", "count"])
    a["sr"] = perf["mean"].where(perf["count"] >= 5)
    sec = sector_table(a)
    sec.to_parquet(D / "sectors.parquet")

    def unstack(x):
        return (
            x.set_axis(pd.MultiIndex.from_frame(d[["date", "symbol"]]))
            .unstack()
            .reindex_like(c)
        )

    n = g.r.transform("size")
    peer = unstack(((g.r.transform("sum") - d.r) / (n - 1)).where(n >= 5))
    gap = np.expm1(np.log1p(peer).rolling(15).sum()) - ret(c, 15)
    add("gap", gap)
    add("closure", -gap.diff(3))
    add("gapAccel", -gap.diff(3).diff(3))
    add("rs3", ret(c, 3) - np.expm1(np.log1p(peer).rolling(3).sum()))
    # Causal two-factor least squares. Market and sector both exclude this stock.
    market = unstack(
        (d.groupby("date").r.transform("sum") - d.r)
        / (d.groupby("date").r.transform("count") - 1)
    )

    def roll(x):
        return x.rolling(40, min_periods=32)

    m = market.where(peer.notna())
    y = r.where(peer.notna())
    mm, ss, ms = roll(m).var(), roll(peer).var(), roll(m).cov(peer)
    det = (mm * ss - ms**2).where(lambda x: x > 1e-14)
    ym, ys = roll(y).cov(m), roll(y).cov(peer)
    b1 = (ym * ss - ys * ms) / det
    b2 = (ys * mm - ym * ms) / det
    resid = (
        y
        - (roll(y).mean() - b1 * roll(m).mean() - b2 * roll(peer).mean()).shift()
        - b1.shift() * m
        - b2.shift() * peer
    )
    add("resid", resid.rolling(3).sum())
    add("residGap", -resid.rolling(10).sum())
    add("residAccel", resid.rolling(3).sum().diff(3))
    d["within"] = g.mom20.rank(pct=True)
    d["wasLeader"] = unstack(d.within).shift().to_numpy()[ii, jj] > 0.90
    leadR = d.r.where(d.wasLeader, 0)
    cnt = g.wasLeader.transform("sum").astype(float) - d.wasLeader.astype(float)
    shock = unstack(
        (
            (leadR.groupby([d.date, d.sector]).transform("sum") - leadR)
            / cnt.replace(0, np.nan)
        )
    )
    for n in [1, 2, 3, 4, 5, 7, 10]:
        add("leader" + str(n), shock.shift(n - 1))
    entry = o.shift(-1)
    ok = (h.shift(-1) > l.shift(-1)) & (entry > 0)
    for k in [1, 3, 5, 7, 10, 15, 20, 30]:
        complete = future(breaks, k, "sum") == 0
        add(
            "exit" + str(k),
            ((lead(c, k) + lead(cash, k) - cash.shift(-1)) / entry - 1).where(
                complete & ok
            ),
        )
        if k in [15, 20]:
            add("peak" + str(k), (future(h, k, "max") / c - 1).where(complete))
    add("mae", (future(l, 20, "min") / c - 1).where(future(breaks, 20, "sum") == 0))
    add("finish", (lead(c, 20) / c - 1).where(future(breaks, 20, "sum") == 0))
    add("opening", entry / c - 1)
    add(
        "delayed",
        ((lead(c, 20) + lead(cash, 20) - cash.shift(-1)) / c.shift(-1) - 1).where(
            ok & (future(breaks, 20, "sum") == 0)
        ),
    )
    for n in [3, 5, 7, 10, 15, 20]:
        add(
            "touch" + str(n),
            (future(h, n, "max") / c - 1).where(future(breaks, n, "sum") == 0),
        )
    d = d.drop(columns=["mom20"]).merge(
        sec.drop(
            columns=[k for k in sec if k.startswith("forward") or k == "leader20"]
        ),
        on=["date", "sector"],
        validate="many_to_one",
    )
    d = d.replace([np.inf, -np.inf], np.nan)
    d.to_parquet(D / "features.parquet")
    print(len(d), len(sec), d.date.min(), d.date.max(), d.sector.nunique())


if __name__ == "__main__":
    build()
