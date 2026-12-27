"""Dated observable vectors and separate, maturity-stamped research labels."""

from pathlib import Path
import os, json
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

ROOT = Path(__file__).parent
CACHE = Path(os.environ.get("NORTHFLOW_REPLAY_DIR", "replay_cache"))
OLD = CACHE / "sf03"
W = CACHE / "sf04"
W.mkdir(exist_ok=True, parents=True)
V = "SF04.1"
END = pd.Timestamp("2026-09-30")
START = pd.Timestamp("2025-07-01")
S0 = "impulse pullback rs3 vol volatility delivery_percentage transition".split()
S1 = (
    S0
    + "slope curve deltaRS breadthLead deliveryRise spa residAccel relativePath".split()
)
G0 = "momentum breadth resilience residual m5".split()
G1 = (
    G0
    + "acceleration velocity participation activity diffusion change volChange".split()
)


def save(k, x):
    x.to_csv(ROOT / (k + ".csv"), index=False, float_format="%.8g")


def lag(x, col, n, key="symbol"):
    # Calendar positions rather than previous surviving rows.
    idx = pd.MultiIndex.from_arrays([x[key], x.pos - n])
    return pd.Series(x.set_index([key, "pos"])[col].reindex(idx).values, index=x.index)


def movement(c):
    a = c[["symbol", "pos", "detected"]].dropna().sort_values(["symbol", "pos"])
    keep = []
    for _, g in a.groupby("symbol"):
        free = -1
        for i, p in zip(g.index, g.pos):
            if p >= free:
                keep.append(i)
                free = p + 20
    return keep


def paths(x, b, horizons, collect):
    counts = []
    j = b.close.columns.get_indexer(x.symbol)
    i = x.pos.to_numpy()
    assert j.min() >= 0 and b.index[i].equals(pd.DatetimeIndex(x.date))

    def get(k, t):
        return b[k].to_numpy(float)[t, j]

    entry = get("open", i + 1)
    ok = (get("high", i + 1) > get("low", i + 1)) & (entry > 0)
    top = np.full(len(x), -np.inf)
    low = -top
    hit = np.zeros(len(x), int)
    fail = hit.copy()
    for n in range(1, max(horizons) + 1):
        t = np.minimum(i + n, len(b) - 1)
        hi = get("high", t) / entry - 1
        lo = get("low", t) / entry - 1
        close = (
            get("close", t) + get("cash_index", t) - get("cash_index", i + 1)
        ) / entry - 1
        ok &= (i + n < len(b)) & (get("breaks", t) == 0) & np.isfinite(hi + lo + close)
        top = np.maximum(hi, top)
        low = np.minimum(lo, low)
        hit[(hit == 0) & (hi >= 0.07)] = n
        fail[(fail == 0) & (lo <= -0.05)] = n
        if n in horizons:
            for target in [3, 5, 7, 10, 15, 20, 30, 50]:
                a = (top >= target / 100) & ok
                counts.append(
                    dict(
                        h=n,
                        target=target,
                        available=ok.sum(),
                        touch=a.sum(),
                        ending=((close >= target / 100) & ok).sum(),
                        frequency=a.sum() / max(ok.sum(), 1),
                    )
                )
        if n in [5, 10, 20]:
            for k, y in dict(
                net=close - 0.006, mfe=top, mae=low, hit=hit, fail=fail
            ).items():
                x[k + str(n)] = np.where(ok, y, np.nan)
            x["end" + str(n)] = pd.to_datetime(
                np.where(ok, b.index[t].values, np.datetime64("NaT"))
            )
    if collect:
        save("frequency", pd.DataFrame(counts))
    return x


def sectors(b):
    g = pd.read_parquet(OLD / "dated.parquet")
    g = g[g.date <= END].sort_values(["sector", "date"]).reset_index(drop=True)
    g["pos"] = b.index.get_indexer(g.date)
    g["sigma"] = g.groupby("sector").dayret.transform(lambda a: a.rolling(10).std())
    g["volChange"] = g.sigma - lag(g, "sigma", 5, "sector")
    g["regime"] = g.groupby("date").m20.transform("mean").gt(0)
    g["family"] = np.select(
        [
            g.momentum.gt(0.75) & g.velocity.lt(0.25),
            g.momentum.gt(0.75),
            g.wasWeak.le(0.25) & g.momentum.gt(0.25),
            g.velocity.gt(0.75),
            g.velocity.lt(0.25),
        ],
        ["Exhaustion", "Leader", "Recovery", "Strengthening", "Weakening"],
        "Neutral",
    )
    g["futureLeader"] = g.futureRank.gt(0.75).where(g.futureRank.notna())
    g["version"] = V
    g["id"] = g.date.dt.strftime("%Y%m%d") + "-" + g.sector
    g["marketRelative"] = g.f5 - g.groupby("date").f5.transform("mean")
    g["end5"] = b.index[g.pos + 5]
    return g.dropna(subset=["momentum"]).reset_index(drop=True)


def stocks(b, small=False):
    cols = "date symbol pos sector industry confirmed turn liquidity vol delivery_percentage volume fast slow br drop recovery impulse pullback retention range3 range5 range10 range15 dry higherLow atr clv downside pressure efficiency speed volatility rs3 resid residAccel gap spa breadth transition mom20 current continuation shadow reversal activated leader emergent exhausted".split()
    d = pd.read_parquet(OLD / "enriched.parquet", columns=cols)
    if small:
        d = d[d.symbol.isin(d.symbol.unique()[:20])]
    d = d.reset_index(drop=True)
    assert d.date.max() <= END and d.pos.min() >= 60
    d["version"] = V
    d["id"] = d.date.dt.strftime("%Y%m%d") + "-" + d.symbol
    d["regime"] = d.groupby("date").current.transform("mean").gt(0)
    d["marketBreadth"] = d.groupby("date").fast.transform("mean")
    d["industryRS"] = d.recovery - d.groupby(["date", "industry"]).recovery.transform(
        "mean"
    )
    d["deltaRS"] = d.rs3 - lag(d, "rs3", 3)
    d["deliveryRise"] = d.delivery_percentage - lag(d, "delivery_percentage", 5)
    d["breadthLead"] = lag(d, "breadth", 3) - lag(d, "breadth", 8)
    d["relativePath"] = d.recovery / (d.volatility + 0.001)
    d["slope"] = d.speed / (d.volatility + 0.001)
    d["curve"] = d.slope - lag(d, "slope", 5)
    j = b.close.columns.get_indexer(d.symbol)
    i = d.pos.values
    prices = b.close.to_numpy()
    for n in (1, 2, 3, 5, 10, 15, 20, 30, 60):
        d["path" + str(n)] = prices[i - n, j] / prices[i, j] - 1
    d["family"] = np.select(
        [
            d.continuation,
            d.shadow & d.activated,
            d.shadow,
            d.reversal,
            d.br & (lag(d, "range15", 1) < 0.12),
            d.br,
            d.leader,
            d.emergent,
            d.exhausted,
            d.recovery > 0.05,
            (d.speed > 0) & (d.path10 < 0),
        ],
        [
            "Base 2",
            "Activated shadow",
            "Laggard",
            "Recovery",
            "Coiled breakout",
            "Breakout",
            "Leader",
            "Emerging",
            "Exhaustion",
            "Expansion",
            "Trend start",
        ],
        "Ordinary",
    )
    d["leg"] = np.select(
        [d.continuation & (d.path60 < -0.2), d.continuation, d.impulse.lt(0.05)],
        ["Extended", "Second", "First"],
        "Other",
    )
    d["impulseBin"] = pd.cut(
        d.impulse, [-np.inf, 0.05, 0.1, 0.15, 0.20, 0.30, np.inf], right=False
    ).astype(str)
    d = paths(d, b, [2, 3, 5, 7, 10, 15, 20, 30, 60], not small)
    d["outcome"] = np.select(
        [d.net20.isna(), d.net20 >= 0.05, d.net20 <= 0],
        ["Unavailable", "Success", "Failure"],
        "Ambiguous",
    )
    d["detected"] = pd.to_datetime(
        np.where(
            d.hit20 > 0,
            b.index[
                np.minimum(i + d.hit20.fillna(0).astype(int).values, len(b) - 1)
            ].values,
            np.datetime64("NaT"),
        )
    )
    d["event"] = d.index.isin(movement(d))
    d["failureType"] = np.select(
        [
            d.net20.isna(),
            (d.net20 <= 0) & d.br & (d.mfe20 >= 0.03),
            (d.net20 <= 0) & d.br,
            (d.net20 <= 0) & d.continuation,
            (d.net20 <= 0) & d.reversal & (d.net5 > 0),
            d.mae20 < -0.15,
            (d.net20 <= 0) & (d.mfe20 >= 0.07),
        ],
        [
            "Missing",
            "Bull trap",
            "Failed breakout",
            "Failed continuation",
            "Relief rally",
            "Drawdown",
            "Round trip",
        ],
        "Other",
    )
    return d


def controls(d):
    # Same date, sector and ex-ante membership. Reject distant controls.
    pairs = []
    cols = ["liquidity", "volatility", "impulse", "speed", "vol"]
    for _, g in d[d.net20.notna()].groupby("date"):
        z = g[cols].rank(pct=True).fillna(0.5)
        for _, a in g.groupby("sector"):
            c = a[a.net20 <= 0]
            t = a[a.event & (a.net20 >= 0.05)]
            if c.empty or t.empty:
                continue
            dist, ind = cKDTree(z.loc[c.index]).query(z.loc[t.index])
            pairs.extend(
                (i, j, r) for i, j, r in zip(t.index, c.index[ind], dist) if r <= 0.65
            )
    return pd.DataFrame(pairs, columns=["case", "control", "distance"])


def anatomy(d, g):
    p = controls(d)
    a = d.loc[p.case].reset_index(drop=True)
    c = d.loc[p.control].reset_index(drop=True)
    assert (a.date == c.date).all() and (a.sector == c.sector).all()
    p["eventID"] = a.id
    p["controlID"] = c.id
    p.to_parquet(W / "pairs.parquet")
    rows = []
    for k in S1 + [
        "efficiency",
        "dry",
        "higherLow",
        "atr",
        "turn",
        "pressure",
        "marketBreadth",
        "industryRS",
        "downside",
        "range3",
        "range5",
        "range10",
        "retention",
        "drop",
        "clv",
    ]:
        if k not in d:
            continue
        gap = a[k] - c[k]
        rows.append(
            dict(
                feature=k,
                n=gap.count(),
                standardized=gap.mean() / gap.std() if gap.std() > 0 else np.nan,
                early=gap[a.date < "2026"].mean(),
                later=gap[a.date >= "2026"].mean(),
                difference=gap.mean(),
            )
        )
    save("matched", pd.DataFrame(rows))
    save(
        "patterns",
        d.groupby(["family", "outcome"])
        .agg(
            n=("id", "size"),
            events=("event", "sum"),
            mean=("net20", "mean"),
            downside=("mae20", "mean"),
            rs=("deltaRS", "mean"),
            delivery=("deliveryRise", "mean"),
            breadth=("breadthLead", "mean"),
        )
        .reset_index(),
    )
    save(
        "timing",
        d.groupby(["sectorTiming", "leg", "outcome"])
        .size()
        .rename("count")
        .reset_index(),
    )
    save("failures", d.groupby("failureType").size().rename("count").reset_index())
    keep = g[g.momentum.le(0.75) & g.futureRank.notna()].copy()
    keep["lead"] = keep.futureLeader.astype(bool)
    for n in [2, 5, 10]:
        for k in ["momentum", "breadth", "share"]:
            keep[k + str(n)] = lag(g, k, n, "sector").loc[keep.index]
    save(
        "transitions",
        keep.groupby(["family", "lead"])
        .agg(
            n=("date", "size"),
            **{
                k: (k, "mean")
                for k in G1
                + [
                    "marketRelative",
                    "momentum2",
                    "momentum5",
                    "momentum10",
                    "breadth2",
                    "breadth5",
                    "breadth10",
                    "share2",
                    "share5",
                    "share10",
                ]
            }
        )
        .reset_index(),
    )
    q = d[d.continuation].merge(
        pd.read_parquet(
            OLD / "continuation.parquet", columns=["date", "symbol", "compression"]
        ),
        on=["date", "symbol"],
    )
    q["tight"] = q.compression > 0.5
    save(
        "compression",
        q.groupby(["impulseBin", "regime", "tight"])
        .net20.agg(["count", "mean", "median"])
        .reset_index(),
    )
    print(
        "rows, distinct events, matched, sectors", len(d), d.event.sum(), len(p), len(g)
    )


def run(small=False):
    b = pd.read_parquet(OLD / "bars.parquet")
    assert b.index.max() == pd.Timestamp("2026-10-30")
    d = stocks(b, small)
    prior = pd.read_parquet(OLD / "paths.parquet", columns=["date", "symbol", "net20"])
    chk = d.merge(prior, on=["date", "symbol"])
    assert len(chk) and np.allclose(chk.net20_x, chk.net20_y, equal_nan=True)
    if small:
        print("sample overlaps", len(chk))
        return
    g = sectors(b)
    d["sectorTiming"] = np.select(
        [
            d.mom20 > 0.75,
            g.set_index(["date", "sector"])
            .futureRank.reindex(pd.MultiIndex.from_frame(d[["date", "sector"]]))
            .values
            > 0.75,
        ],
        ["Already leading", "Leading after five"],
        "Neither",
    )
    anatomy(d, g)
    d.to_parquet(W / "stocks.parquet")
    g.to_parquet(W / "sectors.parquet")
