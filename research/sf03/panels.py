"""Build only the missing views beside cached SF01/SF02 panels."""

import csv, hashlib
import numpy as np
import pandas as pd
from .stats import D, CACHE, WORK, OUT, save
from research.sf02.features import rank, kalman

H = [2, 3, 4, 5, 7, 10]


def load():
    x = pd.read_parquet(D / "features.parquet")
    p = pd.read_parquet(
        D / "bars.parquet",
        columns=[
            "symbol",
            "date",
            "adjusted",
            "breaks",
            "open",
            "high",
            "low",
            "close",
            "cash_index",
            "shares",
        ],
    )
    assert p.date.max() == pd.Timestamp("2026-10-30")
    p = p[p.symbol.isin(x.symbol)].pivot(index="date", columns="symbol").sort_index()
    p.to_parquet(WORK / "bars.parquet")
    r = p.adjusted.where(p.breaks.eq(False))
    x["next"] = (
        r.shift(-1)
        .stack()
        .reindex(pd.MultiIndex.from_frame(x[["date", "symbol"]]))
        .to_numpy()
    )
    x["nextDate"] = x.date.map(pd.Series(p.index, index=p.index).shift(-1))
    x.to_parquet(WORK / "base.parquet")
    return x, p.index


def aggregate(x, key, dates):
    a = x.groupby(["date", key])
    b = x.groupby(["nextDate", key]).next.agg(["count", "mean"])
    sr = b["mean"].where(b["count"] >= 5).unstack().reindex(dates)
    sr.index.name = "date"
    breadth = a.fast.mean().unstack().reindex_like(sr)
    turn = a.turn.sum().unstack().reindex_like(sr)
    hhi = (
        (a.squared.sum() / a.gain.sum().replace(0, np.nan) ** 2)
        .unstack()
        .reindex_like(sr)
    )
    return sr, breadth, turn, hhi


def official():
    names = [
        "Nifty Auto",
        "Nifty Bank",
        "Nifty Energy",
        "Nifty FMCG",
        "Nifty IT",
        "Nifty Media",
        "Nifty Metal",
        "Nifty Pharma",
        "Nifty Realty",
        "Nifty Consumer Durables",
    ]
    rows = []
    files = sorted((CACHE / "nse").glob("i*.csv"))
    for file in files:
        dt = file.stem[1:]
        if dt > "2026-10-30":
            continue
        with file.open(encoding="utf-8-sig", errors="replace") as f:
            for z in csv.reader(f):
                if z and z[0] in names:
                    rows.append([dt, z[1], z[0], z[5]])
    a = pd.DataFrame(rows, columns=["date", "reported", "sector", "close"])
    a["date"] = pd.to_datetime(a.date)
    assert (a.date == pd.to_datetime(a.reported, format="%d-%m-%Y")).all()
    level = a.pivot(index="date", columns="sector", values="close").astype(float)
    assert len(level) > 400
    return level.pct_change(fill_method=None)


def momentum(r, n):
    return np.expm1(np.log1p(r).rolling(n).sum())


def avg(*xs):
    return sum(xs) / len(xs)


def mine(r, breadth=None, turn=None, hhi=None, prior=None):
    # Relative measures against equal-weight sectors, neutral missing components.
    r = r.sort_index()
    m = r.mean(axis=1)
    logrel = np.log1p(r).sub(np.log1p(m), axis=0)
    s20 = momentum(r, 20)
    score = rank(s20)
    out = {
        "momentum": score,
        "short": rank(momentum(r, 5)),
        "m20": s20,
        "m5": momentum(r, 5),
        "dayret": r,
    }
    for n in H:
        out["f" + str(n)] = momentum(r, n).shift(-n)
    out["consistency"] = (
        sum(
            (momentum(r, n).gt(momentum(m, n), axis=0)).astype(float)
            for n in [2, 3, 5, 10, 20]
        )
        / 5
    )
    out["velocity"] = avg(*[rank(score.diff(n)) for n in [2, 3, 4, 5]])
    out["acceleration"] = avg(
        rank(logrel.rolling(3).sum().diff(3)), rank(score.diff(3).diff(3))
    )
    if prior is None:
        beta = r.rolling(45).cov(m).div(m.rolling(45).var(), axis=0)
        alpha = r.rolling(45).mean() - beta.mul(m.rolling(45).mean(), axis=0)
        residual = r - alpha.shift() - beta.shift().mul(m, axis=0)
        out["residual"] = rank(residual.rolling(5).sum())
        out["resilience"] = rank(
            r.sub(m, axis=0).where(m.lt(0), axis=0).rolling(40, min_periods=5).mean()
        )
        out["kalman"] = rank(kalman(logrel.fillna(0).cumsum()).diff(3))
        drift = (logrel / logrel.shift().rolling(30).std() - 0.25).fillna(0).cumsum()
        out["change"] = rank(drift - drift.cummin())
    else:
        for field, k in [
            ("residual", "residual"),
            ("resilience", "resilience"),
            ("kalman", "kalman"),
            ("change", "cusum"),
        ]:
            out[field] = prior.pivot(
                index="date", columns="sector", values=k
            ).reindex_like(r)
    parts = {
        "speed": avg(out["velocity"], out["acceleration"]),
        "residual_change": rank(out["residual"].diff(3)),
        "defense": out["resilience"],
        "turning": avg(out["kalman"], out["change"]),
    }
    out["price_only"] = avg(*[v.fillna(0.5) for v in parts.values()])
    if breadth is not None:
        out["breadth"] = breadth
        out["broadening"] = rank(breadth.diff(3).diff(3))
        parts["participation"] = out["broadening"]
        if hhi is not None:
            out["diffusion"] = avg(rank(-hhi.diff(3)), rank(breadth.diff(3)))
            parts["participation"] = avg(out["broadening"], out["diffusion"])
        if turn is not None:
            share = turn.div(turn.sum(axis=1), axis=0)
            out["share"] = share
            parts["activity"] = rank(share.diff(3).diff(3))
    out.update(parts)
    neutral = {k: v.fillna(0.5) for k, v in parts.items()}
    out["emerging"] = avg(*neutral.values())
    for k in parts:
        out["without_" + k] = avg(*[v for a, v in neutral.items() if a != k])
    out["durable"] = avg(
        score,
        out["consistency"],
        out["resilience"].fillna(0.5),
        out.get("breadth", score).fillna(0.5),
    )
    out["transition"] = avg(out["emerging"], out["durable"])
    out["wasWeak"] = score.shift(5)
    out["futureRank"] = score.shift(-5)
    out["futureBreadth"] = out.get("breadth", score).shift(-5)
    valid = score.notna() & r.notna()
    frames = {k: v.where(valid).stack() for k, v in out.items()}
    a = pd.concat(frames, axis=1)
    a.index.names = ["date", "sector"]
    return a.reset_index()


def run():
    x, dates = load()
    sr, b, v, h = aggregate(x, "sector", dates)
    prior = pd.read_parquet(D / "sectors.parquet")
    broad = pd.read_parquet(CACHE / "sf_sectors.parquet")

    def pivot(k):
        return broad.pivot(index="date", columns="sector", values=k).reindex(dates)

    panels = {
        "dated": mine(sr, b, v, h, prior),
        "industry": mine(*aggregate(x[x.confirmed.eq(True)], "industry", dates)),
        "static": mine(pivot("equal"), pivot("breadth")),
        "official": mine(official().reindex(dates)),
    }
    for name, a in panels.items():
        a.to_parquet(WORK / (name + ".parquet"))
        print(name, len(a), a.sector.nunique(), a.date.max(), flush=True)


if __name__ == "__main__":
    run()
