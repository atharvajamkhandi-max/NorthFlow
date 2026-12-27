"""Path evaluation only after selection. Capital splits into equal staggered sleeves."""

import numpy as np
import pandas as pd
from .stocks import HORIZONS, WORK, START, END
from .stats import save, WINDOWS


def select(x, k, n=5):
    return (
        x.sort_values(["date", k, "symbol"], ascending=[True, False, True])
        .groupby("date")
        .head(n)
    )


def picks():
    rows = []
    deletions = []
    for strategy in HORIZONS:
        d = pd.read_parquet(WORK / (strategy + ".parquet"))
        keys = [
            "A",
            "SF02",
            "sf03",
            "standalone",
            "sectorFirst",
            "overlayA",
            "simple",
            "relativeOnly",
            "breadthOnly",
            "hierarchical",
            "stockRidge",
            "jointRidge",
        ] + [c for c in d if c.startswith("omit_")]
        h = HORIZONS[strategy]
        for k in keys:
            cols = ["date", "symbol", "sector", "pos", "exit" + str(h)]
            x = d[cols + [k]].dropna(subset=[k])
            rows.append(select(x, k)[cols[:-1]].assign(strategy=strategy, model=k))
            if k in ["sf03", "SF02"]:
                for name in x.sector.unique():
                    t = select(x[x.sector != name], k)
                    deletions.append(
                        dict(
                            strategy=strategy,
                            model=k,
                            omitted=name,
                            net=t["exit" + str(h)].mean() - 0.006,
                        )
                    )
        if strategy == "continuation":
            for k in ["A", "SF02", "sf03"]:
                rows.append(
                    select(d[d.original], k)[cols[:-1]].assign(
                        strategy="legacy", model=k
                    )
                )
    z = pd.read_parquet(WORK / "enriched.parquet")
    z = z[z.date >= START]
    for key in ["leader", "emergent", "activeShadow", "weakShadow"]:
        rows.append(
            select(z[z[key]], "within")[["date", "symbol", "sector", "pos"]].assign(
                strategy="participants", model=key
            )
        )
    save("stock_deletions", deletions)
    return pd.concat(rows, ignore_index=True), z


def barrier(high, low, opening, close, target, stop):
    t = np.arange(1, high.shape[1] + 1)
    never = len(t) + 1
    th = np.where(high >= target, t, never).min(axis=1)
    sl = np.where(low <= -stop, t, never).min(axis=1)
    tied = (th == sl) & (sl < never)
    fill = opening[np.arange(len(opening)), np.minimum(sl - 1, len(t) - 1)]
    result = np.where(
        th < sl, target, np.where(sl < never, np.minimum(fill, -stop), close)
    )
    return th < sl, tied, result


def path_table(u, base):
    b = pd.read_parquet(WORK / "bars.parquet")
    i = u.pos.to_numpy()
    j = b.close.columns.get_indexer(u.symbol)
    assert j.min() >= 0 and i.max() + 20 < len(b)
    t = i[:, None] + np.arange(1, 21)

    def series(k):
        return b[k].to_numpy(float)[t, j[:, None]]

    o, h, l, c, div, broken = map(
        series, ["open", "high", "low", "close", "cash_index", "breaks"]
    )
    prior = b.close.to_numpy()[i, j, None]
    ent = o[:, 0:1]
    net = (c + div - div[:, 0:1]) / ent - 1
    high = h / ent - 1
    low = l / ent - 1
    valid = (np.cumsum(np.where(broken == 0, 0, 1), axis=1) == 0) & (
        h[:, 0:1] > l[:, 0:1]
    )
    u = u.copy()
    u["gap"] = (ent / prior - 1).ravel()
    for k in range(1, 21):
        u["mark" + str(k)] = net[:, k - 1]
    for n in [1, 3, 5, 7, 10, 15, 20]:
        a = valid[:, n - 1]
        u["net" + str(n)] = np.where(a, net[:, n - 1] - 0.006, np.nan)
    u.to_parquet(WORK / "paths.parquet")
    for n in [5, 10, 20]:
        d = u.copy()
        ok = valid[:, n - 1]
        d["net"] = d["net" + str(n)]
        d["delayed"] = np.where(
            ok, (c[:, n - 1] + div[:, n - 1] - div[:, 0]) / c[:, 0] - 1.006, np.nan
        )
        d["mfe"] = np.where(ok, high[:, :n].max(1), np.nan)
        d["mae"] = np.where(ok, low[:, :n].min(1), np.nan)
        d["priorTouch"] = np.where(ok, (h[:, :n] / prior).max(1) >= 1.07, np.nan)
        d["retrace"] = np.where(ok, (d.mfe >= 0.07) & (d.net < 0), np.nan)
        d["close7"] = np.where(ok, c[:, n - 1] / ent[:, 0] >= 1.07, np.nan)
        d["locked"] = np.where(ok, h[:, n - 1] == l[:, n - 1], np.nan)
        for target in [3, 5, 7, 10, 15, 20]:
            hit = high[:, :n] >= target / 100
            d["hit" + str(target)] = np.where(ok, hit.any(1), np.nan)
            d["time" + str(target)] = np.where(
                ok & hit.any(1), hit.argmax(1) + 1, np.nan
            )
        for stop in [3, 5, 7]:
            win, ties, pay = barrier(
                high[:, :n],
                low[:, :n],
                o[:, :n] / ent - 1,
                net[:, n - 1],
                0.07,
                stop / 100,
            )
            d["win" + str(stop)] = np.where(ok, win, np.nan)
            d["tie" + str(stop)] = np.where(ok, ties, np.nan)
            d["sl" + str(stop)] = np.where(ok, pay - 0.006, np.nan)
        v = base[["date", "symbol", "sector", "exit" + str(n)]].rename(
            columns={"exit" + str(n): "ret"}
        )
        for key, g in [("vsSector", ["date", "sector"]), ("vsMarket", ["date"])]:
            z = v.groupby(g).ret
            v[key] = v.ret - (z.transform("sum") - v.ret) / (
                z.transform("count") - 1
            ).replace(0, np.nan)
        d = d.merge(
            v[["date", "symbol", "vsSector", "vsMarket"]],
            on=["date", "symbol"],
            how="left",
            validate="one_to_one",
        )
        yield n, d


def sleeve(x, n):
    # One sleeve starts each day with 1/n of capital, up to five equal slots.
    # Unmeasurable paths take zero contribution. Sensitivity, not a realized account.
    marks = x[["mark" + str(i) for i in range(1, n + 1)]].to_numpy(copy=True)
    marks -= 0.003
    marks[:, -1] -= 0.003
    marks[~x.net.notna().to_numpy()] = 0
    ix = x.pos.to_numpy() - x.pos.min()
    start = np.zeros((ix.max() + 1, n))
    np.add.at(start, ix, marks / 5)
    account = np.ones(n)
    values = np.ones(n)
    equity = [1.0]
    for t in range(len(start) + n - 1):
        for age in range(min(n, t + 1)):
            k = t - age
            if k >= len(start):
                continue
            slot = k % n
            values[slot] = account[slot] * (1 + start[k, age])
            if age == n - 1:
                account[slot] = values[slot]
        equity.append(values.mean())
    curve = np.array(equity)
    ret = curve[1:] / curve[:-1] - 1
    return dict(
        maxDD=(curve / np.maximum.accumulate(curve) - 1).min(),
        portfolio=curve[-1] - 1,
        sharpe=ret.mean() / ret.std() * np.sqrt(252) if ret.std() > 0 else np.nan,
        sortino=(
            ret.mean() / np.sqrt(np.mean(np.minimum(ret, 0) ** 2)) * np.sqrt(252)
            if np.any(ret < 0)
            else np.nan
        ),
    )


def run(reuse_selections=False):
    if reuse_selections:
        choices = pd.read_parquet(WORK / "selections.parquet")
        base = pd.read_parquet(WORK / "enriched.parquet")
        base = base[base.date >= START]
    else:
        choices, base = picks()
        choices.to_parquet(WORK / "selections.parquet")
    keep = choices[["date", "pos", "symbol"]].drop_duplicates()
    reports = []
    daily = []
    regimes = []
    timing = []
    reg = base.groupby("date").current.mean()
    for n, paths in path_table(keep, base):
        x = choices.merge(paths, on=["date", "pos", "symbol"], validate="many_to_one")
        for (s, k), a in x.groupby(["strategy", "model"]):
            if n != HORIZONS.get(s, 10 if s == "legacy" else 5) and k not in [
                "A",
                "SF02",
                "sf03",
                "jointRidge",
                "hierarchical",
            ]:
                continue
            core = dict(strategy=s, model=k, h=n)
            daily.append(a.groupby("date").net.mean().reset_index().assign(**core))
            for w, dates in WINDOWS.items():
                v = a[a.date.between(*dates)]
                if not len(v):
                    continue
                avg = (
                    v.select_dtypes(include="number")
                    .drop(columns=["pos"] + ["mark" + str(i) for i in range(1, 21)])
                    .mean()
                )
                good = v.net.dropna()
                measures = (
                    sleeve(v, n)
                    if n == HORIZONS.get(s, 10 if s == "legacy" else 5)
                    else {}
                )
                reports.append(
                    dict(
                        **core,
                        window=w,
                        signals=len(v),
                        dates=v.date.nunique(),
                        fills=len(good),
                        positive=(good > 0).mean(),
                        gross=good.mean() + 0.006,
                        net30bp=good.mean() + 0.003,
                        net100bp=good.mean() - 0.004,
                        tail10=good.quantile(0.1),
                        median=good.median(),
                        **measures,
                        **avg.to_dict()
                    )
                )
            if n == HORIZONS.get(s, 10 if s == "legacy" else 5):
                for market, b in a.groupby(a.date.map(reg).gt(0)):
                    regimes.append(
                        dict(
                            **core,
                            rising=market,
                            picks=len(b),
                            net=b.net.mean(),
                            mae=b.mae.mean(),
                            hit7=b.hit7.mean()
                        )
                    )
                if k in ["sf03", "A", "SF02"]:
                    for bucket, b in a.groupby(
                        pd.cut(a.gap, [-np.inf, -0.01, 0.01, 0.03, np.inf]),
                        observed=True,
                    ):
                        timing.append(
                            dict(
                                **core,
                                opening=str(bucket),
                                picks=len(b),
                                net=b.net.mean(),
                                delayed=b.delayed.mean(),
                                mfe=b.mfe.mean(),
                                mae=b.mae.mean()
                            )
                        )
        print(n, len(paths), flush=True)
    pd.concat(daily).to_parquet(WORK / "daily.parquet")
    save("trades", reports)
    save("regimes", regimes)
    save("timing", timing)


if __name__ == "__main__":
    run()
