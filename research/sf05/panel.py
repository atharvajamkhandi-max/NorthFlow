"""Create fixed predictors and path labels in separate stores, indexed by real NSE sessions."""

from .prepare import *
from research.sf03.panels import mine

YEARS = range(2010, 2027)


def read(y, k, cols=None):
    return pd.read_parquet(W / f"{k}{y}.parquet", columns=cols)


def summarize():
    info = []
    mapped = []
    stock = []
    prices = []
    last = set()
    for y in YEARS:
        p = read(
            y,
            "raw",
            KEY
            + ["identified", "event", "turnover", "sector", "breaks", "delivery", "r"],
        )
        a = read(y, "obs")
        j = p.groupby("date")
        z = j.agg(
            bars=("symbol", "size"),
            identified=("identified", "sum"),
            turnover=("turnover", "count"),
            delivery=("delivery", "count"),
            mapped=("sector", "count"),
            actions=("event", "sum"),
            breaks=("breaks", "sum"),
        )
        z["applied"] = (p.event & ~p.breaks).groupby(p.date).sum()
        z = z.join(
            a.groupby("date").agg(
                eligible=("symbol", "size"),
                dated=("sector", "count"),
                sectors=("sector", "nunique"),
                trend=("mom", "mean"),
                participation=("fast", "mean"),
            )
        )
        z["year"] = y
        if last:
            z["departedVsPreviousYear"] = len(last - set(p.symbol))
        last = set(p.symbol)
        info.append(z)
        stock.append(a[a.continuation].copy())
        if y >= 2019:
            mapped.append(a[a.sector.notna()].copy())
            prices.append(
                p[p.sector.notna() | p.symbol.isin(a[a.sector.notna()].symbol)][
                    KEY + ["r", "breaks"]
                ].copy()
            )
        del a, p, j
        gc.collect()
    cov = pd.concat(info).fillna(0)
    cov["observedGap"] = cov.index.to_series().diff().dt.days
    save("coverage", cov.reset_index())
    dates = cov.index
    save(
        "yearly",
        cov.reset_index()
        .groupby("year")
        .agg(
            first=("date", "min"),
            last=("date", "max"),
            sessions=("date", "size"),
            bars=("bars", "sum"),
            identified=("identified", "sum"),
            delivery=("delivery", "sum"),
            actions=("actions", "sum"),
            applied=("applied", "sum"),
            breaks=("breaks", "sum"),
            eligible=("eligible", "mean"),
            dated=("dated", "mean"),
            sectors=("sectors", "mean"),
            maxGap=("observedGap", "max"),
            exitsProxy=("departedVsPreviousYear", "max"),
        )
        .reset_index(),
    )
    long = pd.concat(stock, ignore_index=True)
    long["market"] = long.date.map(cov.trend)
    long["participation"] = long.date.map(cov.participation)
    long["pos"] = dates.get_indexer(long.date)
    long.to_parquet(W / "broad.parquet", index=False)
    print("long", len(long), len(dates), flush=True)
    del long, stock
    a = pd.concat(mapped, ignore_index=True)
    prices = pd.concat(prices, ignore_index=True)
    del mapped
    a["pos"] = dates.get_indexer(a.date)
    a["market"] = a.date.map(cov.trend)
    a["participation"] = a.date.map(cov.participation)
    # Prior eligible constituents, including removals at t. No requirement to survive in the sample.
    j = prices.set_index(KEY)
    k = a.loc[a.pos < len(dates) - 1, ["symbol", "sector", "pos"]].copy()
    k["date"] = dates[k.pos + 1]
    k["move"] = j.r.where(~j.breaks).reindex(pd.MultiIndex.from_frame(k[KEY])).values
    r = k.groupby(["date", "sector"]).move.agg(["count", "mean"])
    del prices, j, k
    sr = r["mean"].where(r["count"] >= 5).unstack().reindex(dates)
    agg = a.groupby(["date", "sector"])
    breadth = agg.fast.mean().unstack().reindex_like(sr)
    turn = agg.turn.sum().unstack().reindex_like(sr)
    gain = a.r.clip(lower=0)
    keys = [a.date, a.sector]
    hhi = (
        (
            gain.pow(2).groupby(keys).sum()
            / gain.groupby(keys).sum().replace(0, np.nan).pow(2)
        )
        .unstack()
        .reindex_like(sr)
    )
    sectors = mine(sr, breadth, turn, hhi)
    sectors["pos"] = dates.get_indexer(sectors.date)
    sectors["market"] = sectors.date.map(cov.trend)
    sectors["symbol"] = sectors.sector
    sectors["risk5"] = sectors.groupby("sector").dayret.transform(
        lambda x: x.rolling(5).std()
    )
    sectors.dropna(subset=["momentum"]).to_parquet(W / "groups.parquet", index=False)
    sr.to_parquet(W / "returns.parquet")
    peer = ((agg.r.transform("sum") - a.r) / (agg.r.transform("count") - 1)).where(
        agg.r.transform("count") >= 5
    )

    def previous(series, n):
        return series.reindex(pd.MultiIndex.from_arrays([a.pos - n, a.symbol])).values

    ix = pd.MultiIndex.from_frame(a[["pos", "symbol"]])
    q = pd.Series(np.log1p(peer.values), index=ix)
    rel = np.zeros(len(a))
    for n in range(15):
        rel += previous(q, n)
        if n == 2:
            a["rs3"] = a.rs - np.expm1(rel)
    a["gap"] = np.expm1(rel) - a.momentum
    a["priorLeader"] = (
        previous(pd.Series(agg.mom.rank(pct=True).values, index=ix), 1) > 0.90
    )
    a = a.merge(
        sectors[
            [
                "date",
                "sector",
                "momentum",
                "breadth",
                "transition",
                "acceleration",
                "m20",
            ]
        ],
        on=["date", "sector"],
        suffixes=("", "Sector"),
    )
    a["shadow"] = (a.gap > 0.03) & (a.momentumSector > 0.75) & ~a.priorLeader
    a["support"] = a.transition * a.rs
    a["retained"] = a.impulse + a.pullback
    a["spread"] = a.mom - a.m20
    # Reuse exact original pools and observable variables where available.
    old = pd.read_parquet(
        CACHE / "sf04/stocks.parquet",
        columns=KEY
        + [
            "shadow",
            "continuation",
            "rs3",
            "gap",
            "transition",
            "higherLow",
            "efficiency",
            "speed",
            "volatility",
        ],
    )
    a = a.merge(old, on=KEY, how="left", suffixes=("", "Prior"))
    for f, c in [
        ("shadow", "shadowPrior"),
        ("continuation", "continuationPrior"),
        ("rs3", "rs3Prior"),
        ("gap", "gapPrior"),
        ("transition", "transitionPrior"),
        ("eff", "efficiency"),
        ("higher", "higherLow"),
        ("speed", "speedPrior"),
        ("sigma", "volatility"),
    ]:
        a[f] = a[c].where(a[c].notna(), a[f]).astype(a[f].dtype)
    a["support"] = a.transition * a.rs
    a = a[a.shadow | a.continuation].copy()
    a.to_parquet(W / "dated.parquet", index=False)
    print("dated", len(a), a.date.min(), a.date.max(), flush=True)
    return dates


def paths(a, p, dates):
    # Fixed slots, no prescreen on future path quality.
    keys = pd.MultiIndex.from_frame(p[KEY])
    names = a.symbol.values
    pos = a.pos.to_numpy()
    idx = np.minimum(pos[:, None] + np.arange(1, 21), len(dates) - 1)
    hit = keys.get_indexer(
        pd.MultiIndex.from_arrays([dates[idx.ravel()], np.repeat(names, 20)])
    ).reshape(idx.shape)

    def at(k):
        return p[k].values[hit]

    val = (
        (hit >= 0) & (~at("breaks")) & ((pos[:, None] + np.arange(1, 21)) < len(dates))
    )
    valid = np.logical_and.accumulate(val, axis=1) & (
        at("high")[:, 0:1] > at("low")[:, 0:1]
    )
    ent = at("open")[:, 0:1]
    share = np.cumprod(at("factor"), axis=1) / at("factor")[:, 0:1]
    cash = np.cumsum(share * at("cash"), axis=1) - at("cash")[:, 0:1]
    high = at("high") * share / ent - 1
    low = at("low") * share / ent - 1
    raw = (at("close") * share + cash) / ent - 1
    gap = (
        ent[:, 0]
        * at("factor")[:, 0]
        / p.close.reindex(p.index).values[
            keys.get_indexer(pd.MultiIndex.from_frame(a[KEY]))
        ]
        - 1
    )
    return pack(a, raw, high, low, valid, gap, 0.006)


def pack(a, r, hi, lo, ok, gap, cost):
    vals = dict(gapOpen=gap)
    marks = np.where(ok, r, np.nan)
    for i in range(20):
        vals[f"m{i+1}"] = marks[:, i].astype("float32")
    for h in [3, 5, 10, 20]:
        good = ok[:, h - 1]

        def first(flag):
            return np.where(flag.any(1), flag.argmax(1) + 1, 0)

        t = first(hi[:, :h] >= 0.07)
        s = first(lo[:, :h] <= -0.05)
        for k, v in dict(
            net=r[:, h - 1] - cost,
            mfe=hi[:, :h].max(1),
            mae=lo[:, :h].min(1),
            hit=t,
            fail=s,
        ).items():
            vals[k + str(h)] = np.where(good, v, np.nan).astype("float32")
    return pd.concat([a[KEY].reset_index(drop=True), pd.DataFrame(vals)], axis=1)


def build_labels(dates):
    a = pd.concat(
        [
            pd.read_parquet(W / (k + ".parquet"), columns=KEY + ["pos"])
            for k in ["broad", "dated"]
        ]
    ).drop_duplicates(KEY)
    for y in YEARS:
        f = W / f"labels{y}.parquet"
        if f.exists():
            continue
        cols = KEY + " open high low close cash factor breaks".split()
        x = a[a.date.dt.year == y].copy()
        p = read(y, "raw", cols)
        if y < 2026:
            z = read(y + 1, "raw", cols)
            p = pd.concat([p, z[z.date.isin(z.date.unique()[:20])]], ignore_index=True)
            del z
        t = paths(x, p, dates)
        t.to_parquet(f, index=False)
        del p, t
        gc.collect()
    g = pd.read_parquet(W / "groups.parquet")
    sr = pd.read_parquet(W / "returns.parquet")
    i = g.pos.values[:, None] + np.arange(1, 21)
    r = sr.values[np.minimum(i, len(sr) - 1), sr.columns.get_indexer(g.symbol)[:, None]]
    r = np.cumprod(1 + r, axis=1) - 1
    z = pack(g, r, r, r, np.isfinite(r) & (i < len(sr)), 0.0, 0.0)
    z.to_parquet(W / "sector_labels.parquet", index=False)


if __name__ == "__main__":
    t = time.monotonic()
    dates = (
        summarize()
        if not (W / "dated.parquet").exists()
        else pd.DatetimeIndex(pd.read_csv(ROOT / "coverage.csv").date)
    )
    build_labels(dates)
    print("panel seconds", time.monotonic() - t)
