"""Frozen scores and regularized chronological comparators. No outcome-based screening."""

from .stats import WORK, START, END, save, paired
from research.sf02.models import design, rule, estimate
from research.sector_first.fit import standardize
import numpy as np
import pandas as pd

HORIZONS = {"continuation": 10, "reversal": 10, "shadow": 5}
BASE = {"continuation": "H", "reversal": "G", "shadow": "I"}
LAGS = ["leader" + str(k) for k in range(1, 6)]


def load():
    d = pd.read_parquet(WORK / "base.parquet")
    s = pd.read_parquet(WORK / "dated.parquet").dropna(subset=["momentum"])
    d = d.merge(
        s[
            [
                "date",
                "sector",
                "transition",
                "durable",
                "broadening",
                "acceleration",
                "emerging",
                "m20",
                "change",
            ]
        ],
        on=["date", "sector"],
    )
    b = pd.read_parquet(WORK / "bars.parquet")
    i, j = b.index.get_indexer(d.date), b.close.columns.get_indexer(d.symbol)
    assert (i >= 0).all() and (j >= 0).all() and (i == d.pos).all()

    def get(k, x):
        d[k] = x.to_numpy()[i, j]

    rng = b.high - b.low
    get("nr", sum((rng <= rng.rolling(n).min()).astype(int) for n in [2, 3, 5, 7]))
    get("own", b.adjusted)
    for k in range(1, 5):
        get("own" + str(k), b.adjusted.shift(k))
    get("priceChange", b.close.pct_change(15, fill_method=None))
    tv = d.pivot(index="date", columns="symbol", values="turn").reindex_like(b.close)
    get("turnsurge", tv / tv.shift().rolling(10, min_periods=5).mean())
    d["turning"] = d.speed + d.residAccel
    d["effImpulse"] = d.impulse / d.volatility.replace(0, np.nan)
    d["divergence"] = d.rs3 - d.recovery.clip(lower=0) * 0.5
    d["risk"] = d.volatility + d.downside.fillna(1) * 0.01
    d["strong"] = d.mom20 > 0.75
    d["leader"] = d.strong & (d.within > 0.9)
    d["emergent"] = (
        d.strong & (d.within <= 0.9) & (d.within > 0.5) & (d.rs3 > 0) & (d.spa > 0)
    )
    d = design(d[d.date.le(END) & d.v32.notna()].copy())
    d["original"] = d.continuation
    d["continuation"] = (d.impulse >= 0.05) & d.pullback.between(-0.15, 0)
    d["activeShadow"] = d.shadow & d.activated
    d["weakShadow"] = d.shadow & ~d.activated
    return d.replace([np.inf, -np.inf], np.nan).sort_values(["date", "symbol"])


def parts(d, strategy):
    def mean(keys):
        v = []
        for k in keys.split():
            x = d.groupby("date")[k.lstrip("-")].rank(pct=True).fillna(0.5)
            v.append(1 - x if k.startswith("-") else x)
        return sum(v) / len(v)

    if strategy == "continuation":
        return dict(
            impulseQ=mean("effImpulse prior30 retQuality pullback"),
            compression=mean("-range2 -range3 -range5 -atr nr"),
            baseFlow=mean("-dry higherLow clv delivery_percentage"),
            relative=mean("rs3 closure resid -exhausted"),
        )
    if strategy == "shadow":
        return dict(
            gapQ=mean("gapQuality residGap"),
            closing=mean("closure gapAccel rs3"),
            independentMove=mean("resid residAccel higherLow"),
            activation=mean("spa turnsurge -downside transfer"),
        )
    return dict(
        divergent=mean("divergence speed"),
        structure=mean("-downside higherLow -atr"),
        turn=mean("turning residAccel"),
        support=mean("pressure clv turnsurge"),
    )


def rolling(d, cols, h):
    pred = np.full(len(d), np.nan)
    dates = d.date
    for q in pd.date_range("2025-07-01", "2026-07-01", freq="QS"):
        te = dates.between(q, q + pd.DateOffset(months=3), inclusive="left")
        if not te.any():
            continue
        y = d["exit" + str(h)]
        tr = (d.pos < d.loc[te, "pos"].min() - 22) & y.notna()
        assert tr.sum() >= 100 and d.pos[tr].max() + 20 < d.pos[te].min() - 2
        a, b = standardize(
            d.loc[tr, cols].to_numpy(float), d.loc[te, cols].to_numpy(float)
        )
        pred[te] = estimate(a, y[tr].clip(-0.25, 0.25).to_numpy(), b)
    return pred


def score(d, strategy):
    d = d.copy()
    rule(d)
    blocks = parts(d, strategy)
    for k, x in blocks.items():
        d[k] = x
    d["standalone"] = sum(blocks.values()) / len(blocks)
    d["sectorSignal"] = d.transition.fillna(0.5)
    d["sf03"] = 0.8 * d.standalone + 0.2 * d.sectorSignal
    d["hierarchical"] = 0.5 * d.sectorSignal + 0.5 * d.groupby(
        ["date", "sector"]
    ).standalone.rank(pct=True)
    d["sectorFirst"] = d.sectorSignal.round(2) + 0.009 * d.standalone
    d["overlayA"] = 0.8 * d.A + 0.2 * d.sectorSignal
    d["simple"] = d.priceChange
    d["relativeOnly"] = d.rs3
    d["breadthOnly"] = d.breadth
    d["SF02"] = d[BASE[strategy]]
    for k in blocks:
        d["omit_" + k] = 0.8 * (4 * d.standalone - d[k]) / 3 + 0.2 * d.sectorSignal
    h = HORIZONS[strategy]
    independent = [
        "impulse",
        "retQuality",
        "range2",
        "range3",
        "range5",
        "dry",
        "speed",
        "higherLow",
        "clv",
        "volatility",
        "atr",
        "pressure",
        "liquidity",
        "priceChange",
    ]
    cols = independent + [
        "sectorSignal",
        "acceleration",
        "breadth",
        "resilience",
        "rs3",
        "gap",
        "resid",
        "closure",
    ]
    d["stockRidge"] = rolling(d, independent, h)
    d["jointRidge"] = rolling(d, cols, h)
    return d[d.date >= START].copy()


def transmission(d):
    # Restricted vs unrestricted pooled distributed-lag forecasting, not a causal assertion.
    cols = [
        "own",
        "own1",
        "own2",
        "own3",
        "own4",
        "m20",
        "rs3",
        "volatility",
        "liquidity",
        "within",
        "resid",
        "gap",
        "speed",
        "turnsurge",
        "breadth",
        "current",
        "vol",
    ]
    b = pd.read_parquet(WORK / "bars.parquet")
    i, j = b.index.get_indexer(d.date), b.close.columns.get_indexer(d.symbol)
    for n in (2, 4):
        end = b.close.shift(-n) + b.cash_index.shift(-n) - b.cash_index.shift(-1)
        ok = b.breaks.ne(False).rolling(n).sum().shift(-n).eq(0) & (
            b.high.shift(-1) > b.low.shift(-1)
        )
        d["exit" + str(n)] = (end / b.open.shift(-1) - 1).where(ok).to_numpy()[i, j]
    d["marketControl"] = d.groupby("date").own.transform("mean")
    d["peerControl"] = d.groupby(["date", "sector"]).own.transform("mean")
    cols += ["marketControl", "peerControl"]
    rows = []
    for n in range(1, 6):
        a = rolling(d, cols, n)
        b2 = rolling(d, cols + LAGS, n)
        t = d.assign(a=a, b=b2, y=d["exit" + str(n)])
        t = t[(t.date >= START) & t.strong & ~t.leader]
        for pool, mask in [("followers", t.strong), ("shadow", t.shadow)]:
            x = t[mask]
            err = ((x.y - x.a) ** 2 - (x.y - x.b) ** 2).groupby(x.date).mean()

            def picks(k):
                return (
                    x[x.groupby("date")[k].rank(method="first", ascending=False) <= 5]
                    .groupby("date")
                    .y.mean()
                )

            rows.append(
                dict(
                    pool=pool,
                    h=n,
                    incremental_r2=err.mean()
                    / ((x.y - x.a) ** 2).groupby(x.date).mean().mean(),
                    selection_delta=(picks("b") - picks("a")).mean(),
                    **paired(err)
                )
            )
    save("transmission", rows)


def run():
    d = load()
    d.to_parquet(WORK / "enriched.parquet")
    subsets = []
    for strategy in HORIZONS:
        x = score(d[d[strategy]], strategy)
        x.to_parquet(WORK / (strategy + ".parquet"))
        print(strategy, len(x), flush=True)
    transmission(d.copy())


if __name__ == "__main__":
    run()
