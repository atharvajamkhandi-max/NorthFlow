"""SF01 experimental close-only research. Run from repository root."""

from pathlib import Path
import os, sqlite3, hashlib, json
import numpy as np
import pandas as pd
from config.model_v3_2_frozen import FROZEN_INDUSTRY_FACTOR_WEIGHTS as W

OUT = Path(__file__).parent
CACHE = Path(os.getenv("NORTHFLOW_REPLAY_DIR", "replay_cache"))
H = [1, 2, 3, 5, 7, 10, 15, 20, 30, 50, 63, 126, 252]


def ret(c, n):
    return c / c.shift(n) - 1


def index(r):
    return (1 + r.fillna(0)).cumprod().where(r.notna())


def peers(r):
    count = r.count(axis=1)
    return (-r).add(r.sum(axis=1), axis=0).div((count - 1).where(count >= 5), axis=0)


def sector(r, w):
    w = w.where(r.notna())
    out = {"equal": r.mean(axis=1), "median": r.median(axis=1)}
    for key, v in [
        ("liquid", w),
        ("capped", w.clip(upper=3 * w.median(axis=1), axis=0)),
    ]:
        out[key] = (r * v).sum(axis=1) / v.sum(axis=1)
    ranks = r.rank(axis=1, pct=True)
    out["trim"] = r.where((ranks > 0.1) & (ranks <= 0.9)).mean(axis=1)
    return pd.DataFrame(out).where(r.count(axis=1) >= 5, axis=0)


def outcomes(c, o, h, l):
    # Outcome windows never participate in eligibility or ranking.
    out = {}
    for n in [15, 20]:
        out["peak" + str(n)] = h.rolling(n).max().shift(-n) / c - 1
    entry = o.shift(-1)
    ok = (h.shift(-1) > l.shift(-1)) & entry.gt(0)
    out["mae"] = l.rolling(20).min().shift(-20) / c - 1
    out["open20"] = (c.shift(-20) / entry - 1).where(ok)
    out["close20"] = (c.shift(-20) / c.shift(-1) - 1).where(ok)
    out["gap"] = entry / c - 1
    out["stopFirst"] = pd.DataFrame(np.nan, index=c.index, columns=c.columns)
    for t in range(20, 0, -1):
        out["stopFirst"] = (
            out["stopFirst"]
            .mask(h.shift(-t) >= entry * 1.07, 1)
            .mask(l.shift(-t) <= entry * 0.95, 0)
        )
    out["stopFirst"] = (
        out["stopFirst"]
        .fillna(0)
        .where(ok & out["mae"].notna() & out["peak20"].notna())
    )
    return out


def load():
    db = sqlite3.connect("file:data/market_flow.db?mode=ro", uri=True)
    meta = pd.read_sql(
        "select symbol,macro_sector,industry,basic_industry from stocks", db
    ).set_index("symbol")
    db.close()
    paths = sorted(Path("data/chart_history").glob("*.parquet"))
    f = pd.concat([pd.read_parquet(p) for p in paths], ignore_index=True)
    ref = pd.read_csv("data/classification_v3.csv").set_index("symbol")
    meta = meta.join(
        ref[
            [
                "classification_source",
                "classification_confidence",
                "effective_from",
                "effective_to",
                "sector",
            ]
        ]
    )
    meta["verified_history"] = False
    meta["source"] = "stocks snapshot"
    meta["correction"] = ""
    if (OUT / "corrections.csv").exists():
        fixes = pd.read_csv(OUT / "corrections.csv").set_index("symbol")
        meta.update(fixes)
    meta.to_csv(OUT / "classification.csv")
    listed = (
        pd.read_csv("data/nse_listings.csv", parse_dates=["listed"])
        .set_index("symbol")
        .listed
    )
    dates = f.symbol.map(listed)
    bad = (
        (f.date < dates)
        | (f.volume <= 0)
        | (f.low <= 0)
        | (f.high < f[["open", "close", "low"]].max(axis=1))
        | (f.low > f[["open", "close"]].min(axis=1))
    )
    audit = dict(
        raw=len(f),
        invalid_or_prelisting=int(bad.sum()),
        unmapped=int((~f.symbol.isin(meta.index)).sum()),
        files={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
    )
    f = f[~bad & f.symbol.isin(meta.index)].drop_duplicates(
        ["date", "symbol"], keep=False
    )
    f["delivery"] = np.nan
    if (CACHE / "trades.parquet").exists():
        keys = ["symbol", "date", "close", "volume"]
        tr = pd.read_parquet(CACHE / "trades.parquet").drop_duplicates(keys, keep=False)
        f = f.merge(
            tr[keys + ["delivery_percentage"]],
            how="left",
            on=keys,
            validate="one_to_one",
        )
        f["delivery"] = f.delivery_percentage.where(
            f.delivery_percentage.between(0, 100)
        )
    audit["delivery_rows"] = int(f.delivery.count())
    panel = f.pivot(
        index="date",
        columns="symbol",
        values=["close", "open", "high", "low", "volume", "delivery"],
    )
    audit["sessions"] = len(panel)
    audit["jumps_over_25pct"] = int((ret(panel.close, 1).abs() > 0.25).sum().sum())
    audit["span"] = [str(panel.index[i].date()) for i in (0, -1)]
    print(audit, flush=True)
    (OUT / "audit.json").write_text(json.dumps(audit, indent=2))
    return meta, panel


def run():
    meta, p = load()
    c = p.close
    liq = (c * p.volume).rolling(20).mean()
    valid = (liq >= 1e7) & c.ge(10) & c.rolling(51).count().eq(51)
    r = ret(c, 1).where(valid.shift(1, fill_value=False))
    m = r.mean(axis=1)
    market = index(m)
    bench = ret(market, 20)
    if (CACHE / "benchmark.parquet").exists():
        bench = ret(
            pd.read_parquet(CACHE / "benchmark.parquet")["nifty smallcap 250"], 20
        ).reindex(c.index)
    official = pd.read_csv("data/overview_indices.csv", parse_dates=["date"]).pivot(
        index="date", columns="index_name", values="close"
    )
    groups = []
    stocks = []
    for name, sub in meta.groupby("macro_sector"):
        syms = c.columns.intersection(sub.index)
        if len(syms) < 5 or name.upper() in (
            "UNKNOWN",
            "UNCLASSIFIED",
            "OTHER",
            "OTHERS",
        ):
            continue
        a, b, v, hi, lo = c[syms], r[syms], p.volume[syms], p.high[syms], p.low[syms]
        port = sector(b, liq[syms].shift())
        sr = port.equal
        ix = index(sr)
        d = port.copy()
        d["sector"] = name
        d["members"] = b.count(axis=1)
        d["level"] = ix
        for n in H:
            d["m" + str(n)] = ret(ix, n).where(sr.rolling(n).count() == n)
            d["ex" + str(n)] = d["m" + str(n)] - ret(market, n)
        for k in port:
            d[k + "20"] = ret(index(port[k]), 20).where(sr.rolling(20).count() == 20)
        d["consistency"] = d[["ex" + str(n) for n in H]].gt(0).sum(axis=1) / d[
            ["ex" + str(n) for n in H]
        ].count(axis=1)
        d["accel"] = np.log(ix / market).diff(5).diff(5)
        fast = a > a.ewm(span=20, adjust=False).mean()
        slow = a > a.ewm(span=50, adjust=False).mean()
        relvol = v / v.shift().rolling(20).mean()
        d["breadth"] = fast.where(b.notna()).mean(axis=1)
        d["diffusion"] = d.breadth.diff(5)
        d["participation"] = relvol.where(b.notna()).median(axis=1)
        d["resilience"] = (sr - m).where(m < 0).rolling(20, min_periods=3).mean()
        beta = sr.rolling(60).cov(m) / m.rolling(60).var()
        d["residual"] = (sr - beta.shift() * m).rolling(10).sum()
        d["fwd"] = ret(ix, 20).shift(-20).where(sr.rolling(20).count().shift(-20) == 20)
        d["excess"] = d.fwd - ret(market, 20).shift(-20)
        d["breadth_change"] = d.breadth.shift(-20) - d.breadth
        groups.append(d.reset_index())
        keep = valid[syms].mul(sr.notna(), axis=0)
        ii, jj = np.where(keep.to_numpy())
        if not len(ii):
            continue
        tab = pd.DataFrame({"date": c.index[ii], "symbol": syms[jj], "sector": name})

        def add(key, x):
            tab[key] = x.to_numpy()[ii, jj]

        peer = peers(b)
        add("peer15", np.expm1(np.log1p(peer).rolling(15).sum()))
        add(
            "rs3",
            ret(a, 3) - ((peer + 1) * (peer.shift() + 1) * (peer.shift(2) + 1) - 1),
        )
        add("return15", ret(a, 15))
        tab["lag"] = tab.peer15 - tab.return15
        add("impulse", ret(a, 20).shift(3))
        add(
            "retention",
            (a - a.shift(23))
            / (hi.rolling(20).max().shift(3) - a.shift(23)).replace(0, np.nan),
        )
        add("pullback", a / hi.rolling(23).max() - 1)
        for n in [2, 3, 5]:
            add("tight" + str(n), hi.rolling(n).max() / lo.rolling(n).min() - 1)
        add("dry", v.rolling(3).mean() / v.shift(3).rolling(20).mean())
        add("drop", a.shift(3) / hi.shift(3).rolling(45).max() - 1)
        add("recovery", ret(a, 3))
        add(
            "downside",
            b.clip(upper=0).rolling(5).std() - b.clip(upper=0).rolling(20).std(),
        )
        add(
            "delivery",
            p.delivery[syms].rolling(3).mean()
            - p.delivery[syms].shift(3).rolling(15).mean(),
        )
        add("vol", relvol)
        add(
            "priorLeader",
            ret(a, 5)
            .shift(3)
            .where(valid[syms].shift(3, fill_value=False))
            .rank(axis=1, pct=True),
        )
        add("rs20", ret(a, 20).sub(bench, axis=0))
        add("fast", fast)
        add("slow", slow)
        tab["v32"] = 100 * (
            W["breadth_50"] * tab.slow
            + W["relative_strength_20d"] * ((100 * tab.rs20 + 15) / 30).clip(0, 1)
            + W["breadth_20"] * tab.fast
            + W["volume_strength"] * (tab.vol / 2).clip(0, 1)
        )
        for k, x in outcomes(a, p.open[syms], hi, lo).items():
            add(k, x)
        stocks.append(tab)
    sec = (
        pd.concat(groups, ignore_index=True).dropna(subset=["m20"]).sort_values("date")
    )
    for k in [
        "ex20",
        "ex5",
        "accel",
        "breadth",
        "diffusion",
        "participation",
        "residual",
        "resilience",
        "consistency",
        "fwd",
    ]:
        sec[k + "Rank"] = sec.groupby("date")[k].rank(pct=True)
    sec["strength"] = sec[
        [
            "ex20Rank",
            "ex5Rank",
            "breadthRank",
            "residualRank",
            "participationRank",
            "consistencyRank",
        ]
    ].mean(axis=1)
    sec["rankChange"] = (
        sec.ex20Rank
        - sec.set_index(["date", "sector"])
        .ex20Rank.unstack()
        .shift(5)
        .stack()
        .reindex(pd.MultiIndex.from_frame(sec[["date", "sector"]]))
        .to_numpy()
    )
    sec["state"] = np.select(
        [sec.ex20Rank > 0.75, sec.rankChange > 0.15, sec.ex20Rank < 0.25],
        ["Leading", "Emerging", "Lagging"],
        "Middle",
    )
    sec["regime"] = sec.date.map(ret(market, 20)).gt(0)
    sec.to_parquet(CACHE / "sf_sectors.parquet")
    pd.concat(stocks, ignore_index=True).to_parquet(CACHE / "sf_stocks.parquet")
    print("complete", len(sec), flush=True)


if __name__ == "__main__":
    run()
