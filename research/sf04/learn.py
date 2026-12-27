"""Frozen quarterly analogues. Outcomes are indexed separately from observable inputs."""

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from .library import W, OLD, START, END, G0, G1, S0, S1, save
from research.sf03.stats import paired, holm
from research.sf03.trades import sleeve


def retrieve(train, test, fields, h):
    key = "symbol" if "symbol" in train else "sector"
    assert len(train) > 24 and train.pos.max() + h + 2 < test.pos.min()
    a = train[fields].to_numpy(float)
    mu = np.nanmedian(a, axis=0)
    sd = np.nanstd(a, axis=0)

    def z(v):
        return np.nan_to_num((v - mu) / np.maximum(sd, 1e-8)).clip(-4, 4)

    dist, ix = cKDTree(z(a)).query(
        z(test[fields].to_numpy(float)), k=min(48, len(a)), workers=1
    )
    pos = train.pos.values
    names = train[key].values
    ref = np.full((len(test), 24), -1, int)
    distances = np.full(ref.shape, np.nan)
    for row, candidates in enumerate(ix):
        dates = set()
        prior = {}
        n = 0
        for r, i in enumerate(candidates):
            sym = names[i]
            t = int(pos[i])
            if t in dates or any(abs(t - old) < h for old in prior.get(sym, ())):
                continue
            dates.add(t)
            prior.setdefault(sym, []).append(t)
            ref[row, n] = i
            distances[row, n] = dist[row, r] / np.sqrt(len(fields))
            n += 1
            if n == 24:
                break
    return ref, distances


def predict(x, fields, h):
    chunks = []
    for q in pd.date_range("2025-07-01", "2026-07-01", freq="QS"):
        test = x[x.date.between(q, q + pd.DateOffset(months=3), inclusive="left")]
        if test.empty:
            continue
        train = x[(x.pos < test.pos.min() - h - 2) & x.y.notna()]
        refs, dist = retrieve(train, test, fields, h)
        v = train.y.values
        mask = refs >= 0
        n = mask.sum(1)
        out = v[refs]
        est = (np.where(mask, out, 0).sum(1) + 12 * v.mean()) / (n + 12)
        prob = (((out > 0) & mask).sum(1) + 12 * (v > 0).mean()) / (n + 12)
        chunks.append(
            pd.DataFrame(
                dict(
                    estimate=est,
                    prob=prob,
                    prior=(v > 0).mean(),
                    count=n,
                    distance=np.nanmean(dist, axis=1),
                    latestTrain=train.date.max(),
                    refs=list(np.where(mask, train.index.values[refs], -1)),
                ),
                index=test.index,
            )
        )
    return pd.concat(chunks)


def pool(k):
    if k == "sector":
        g = pd.read_parquet(W / "sectors.parquet")
        g = g[g.momentum <= 0.75].copy()
        return g.assign(y=g.f5, baseline=g.momentum), 5
    x = pd.read_parquet(W / "stocks.parquet")
    h = 20 if k == "continuation" else 5
    fields = ["date", "symbol", "A", "SF02", "sf03", "simple", "sectorSignal"] + (
        ["omit_compression"] if h == 20 else []
    )
    old = pd.read_parquet(OLD / (k + ".parquet"), columns=fields)
    d = x[x[k]].merge(old, how="left", on=["date", "symbol"], validate="one_to_one")
    assert d[d.date >= START].sf03.notna().all()
    return (
        d.assign(
            y=d["net" + str(h)], baseline=d.omit_compression if h == 20 else d.sf03
        ),
        h,
    )


def folds(k):
    x, h = pool(k)
    f0, f1 = (G0, G1) if k == "sector" else (S0, S1)
    a = predict(x, f1, h)
    s = predict(x, f0, h)
    a["snapshot"] = s.estimate
    p = x.loc[a.index].join(a)
    p["refs"] = p.refs.map(lambda ids: [x.id.loc[i] for i in ids if i >= 0])
    return p, h


def execution(t, h, b):
    i = t.pos.values
    j = b.close.columns.get_indexer(t.symbol)

    def value(k, n):
        return b[k].to_numpy(float)[i + n, j]

    op = value("open", 1)
    prev = value("close", 0)
    y = t.y.notna().values
    t = t.copy()
    t["openingGap"] = op / prev - 1
    t["confirm"] = value("close", 1) > prev
    end = value("close", h) + value("cash_index", h)
    t["confirmed"] = np.where(
        y & t.confirm & (value("high", 2) > value("low", 2)),
        (end - value("cash_index", 2)) / value("open", 2) - 1.006,
        0,
    )
    trail = np.ones(len(t)) * -1
    alive = y.copy()
    ret = t.y.values.copy()
    for n in range(1, h + 1):
        cash = value("cash_index", n) - value("cash_index", 1)
        t["mark" + str(n)] = (value("close", n) + cash) / op - 1
        stop = alive & (value("low", n) <= trail)
        ret[stop] = ((np.minimum(trail, value("open", n)) + cash) / op - 1.006)[stop]
        alive[stop] = False
        # Trail based on completed closes only, clipped to 4–12%.
        trail = np.maximum(
            trail,
            value("close", n) * (1 - np.clip(3 * t.volatility.values, 0.04, 0.12)),
        )
    t["trailing"] = ret
    return t


def analyze(k, p, h, modelrows, dayrows, calrows):
    stock = k != "sector"
    key = "symbol" if stock else "sector"
    cap = 5 if stock else 3
    models = {
        "reference": "baseline",
        "snapshot": "snapshot",
        "trajectory": "estimate",
        "select": "estimate",
        "regime": "estimate",
    }
    if stock:
        models.update(v32="A", SF02="SF02", momentum="simple", sector="sectorSignal")
        if k == "continuation":
            models.update(SF03="sf03")
    else:
        models.update(SF03="emerging", durable="durable")
    actual = p[p.y.notna()].copy()
    actual["win"] = (actual.y > 0).astype(float)
    actual["bucket"] = np.floor(actual.prob * 10) / 10
    for b, r in actual.groupby("bucket"):
        rates = r.groupby("date").win.mean()
        ci = paired(rates)
        calrows.append(
            dict(
                pool=k,
                bucket=b,
                n=len(r),
                dates=len(rates),
                forecast=r.prob.mean(),
                observed=r.win.mean(),
                dateRate=rates.mean(),
                low=ci.get("low"),
                high=ci.get("high"),
            )
        )
    brier = ((actual.win - actual.prob) ** 2).mean()
    null = ((actual.win - actual.prior) ** 2).mean()
    ece = sum(
        abs(g.win.mean() - g.prob.mean()) * len(g) for _, g in actual.groupby("bucket")
    ) / len(actual)
    print(k, len(p), "Brier vs prior", round(brier, 5), round(null, 5), flush=True)
    for m, col in models.items():
        t = (
            p.sort_values(["date", col, key], ascending=[True, False, True])
            .groupby("date")
            .head(cap)
            .copy()
        )
        if m in ["select", "regime"]:
            keep = (t["count"] >= 8) & (t.estimate > (0.005 if stock else 0.001))
            if m == "regime":
                keep &= t.regime
            t = t[keep]
        days = (
            p[["date", "regime"]].drop_duplicates("date").set_index("date").sort_index()
        )
        days["net"] = t.groupby("date").y.sum().reindex(days.index, fill_value=0) / cap
        days["active"] = t.groupby("date").size().reindex(days.index, fill_value=0)
        days["pool"] = k
        days["model"] = m
        dayrows.append(days.reset_index())
        x = days.net
        stats = paired(x)
        freq = len(t) / (len(x) * cap)
        info = {}
        if stock and len(t):
            t["net"] = t.y
            # Explicit boundary zero rows preserve calendar for selective portfolios.
            edges = pd.DataFrame({"pos": [p.pos.min(), p.pos.max()]})
            info = sleeve(pd.concat([t, edges], ignore_index=True), h)
            info.update(
                confirmedCash=t.confirmed.sum() / (cap * len(x)),
                trailing=t.trailing.mean(),
                gap=t.openingGap.mean(),
                logLiquidity=t.liquidity.mean(),
                sectorWeight=t.groupby(["date", "sector"])
                .size()
                .groupby(level=0)
                .max()
                .mean()
                / cap,
                mae=t["mae" + str(h)].mean(),
                hit7=(t.loc[t.y.notna(), "hit" + str(h)] > 0).mean(),
                avgConcurrent=len(t) * h / (len(x) + h - 1),
            )
        if m == "trajectory":
            info.update(
                brier=brier,
                priorBrier=null,
                ece=ece,
                medianNeighbours=t["count"].median(),
                distance=t.distance.mean(),
            )
        modelrows.append(
            dict(
                pool=k,
                model=m,
                h=h,
                signals=len(t),
                filled=t.y.count(),
                dates=len(x),
                active=(days.active > 0).sum(),
                coverage=freq,
                net=x.mean(),
                trade=t.y.mean(),
                median=t.y.median(),
                gross=t.y.mean() + (0.006 if stock else 0),
                cost30=t.y.mean() + 0.003 if stock else None,
                cost100=t.y.mean() - 0.004 if stock else None,
                early=x[x.index < "2026"].mean(),
                later=x[x.index >= "2026"].mean(),
                up=x[days.regime].mean(),
                down=x[~days.regime].mean(),
                **stats,
                **info
            )
        )


def run():
    b = pd.read_parquet(OLD / "bars.parquet")
    days = []
    models = []
    pred = []
    cal = []
    pairs = []
    for k in ["sector", "continuation", "shadow"]:
        p, h = folds(k)
        if k != "sector":
            p = execution(p, h, b)
        pred.append(
            p[
                [
                    "id",
                    "date",
                    "pos",
                    "sector",
                    "estimate",
                    "snapshot",
                    "prob",
                    "prior",
                    "count",
                    "distance",
                    "latestTrain",
                    "refs",
                    "y",
                ]
            ].assign(pool=k)
        )
        analyze(k, p, h, models, days, cal)
    daily = pd.concat(days)
    for k, d in daily.groupby("pool"):
        z = d.pivot(index="date", columns="model", values="net")
        for alt in z:
            if alt == "trajectory":
                continue
            v = z.trajectory - z[alt]
            for block in ([10, 20, 30] if alt == "reference" else [20]):
                pairs.append(
                    dict(
                        pool=k,
                        comparison=alt,
                        block=block,
                        early=v[v.index < "2026"].mean(),
                        later=v[v.index >= "2026"].mean(),
                        **paired(v, block)
                    )
                )
    r = pd.DataFrame(pairs)
    primary = r.comparison.eq("reference") & r.block.eq(20)
    assert primary.sum() == 3
    r.loc[primary, "holm"] = holm(r.loc[primary, "p"])
    save("comparisons", r)
    save("models", pd.DataFrame(models))
    save("reliability", pd.DataFrame(cal))
    pd.concat(pred).to_parquet(W / "predictions.parquet", index=False)
    daily.to_parquet(W / "daily.parquet", index=False)
