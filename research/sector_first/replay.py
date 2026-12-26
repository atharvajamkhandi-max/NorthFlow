"""SF01. Predefined comparisons. Never screen on a future price."""

import numpy as np
import pandas as pd
from .engine import OUT, CACHE
from .fit import fit, standardize


def top(d, score, n=5):
    return (
        d.dropna(subset=[score])
        .sort_values(["date", score, "symbol"], ascending=[True, False, True])
        .groupby("date")
        .head(n)
    )


def interval(x):
    x = x.dropna().to_numpy()
    if len(x) < 40:
        return np.nan, np.nan
    rng = np.random.default_rng(27)
    ids = rng.integers(0, len(x), (500, (len(x) + 19) // 20, 1))
    draws = x[((ids + np.arange(20)) % len(x)).reshape(500, -1)[:, : len(x)]]
    return np.quantile(draws.mean(axis=1), [0.025, 0.975])


def scores(d):
    d = d.copy()

    def rank(k):
        return d.groupby("date")[k].rank(pct=True)

    d["leader"] = rank("return15") + rank("vol")
    d["continuation"] = rank("retention") - rank("tight3") - rank("dry") + rank("rs3")
    d["reversal"] = rank("recovery") + rank("rs3") - rank("downside") + rank("vol")
    d["shadow"] = rank("rs3") + rank("vol") + rank("diffusion") + rank("lag")
    return d


def predict(d, features, dates):
    d = d.copy()
    for start in pd.date_range("2026-01-01", "2026-10-01", freq="QS"):
        k = dates.searchsorted(start)
        test = (d.date >= start) & (d.date < start + pd.DateOffset(months=3))
        if not test.any():
            continue
        train = d[(d.date < dates[k - 20]) & d.peak20.notna()]
        if len(train) < 100:
            continue
        for key, t in [
            ("logit", train),
            ("rolling", train[train.date >= dates[max(k - 272, 0)]]),
        ]:
            if len(t) < 100:
                continue
            x, z = standardize(
                t[features].to_numpy(float), d.loc[test, features].to_numpy(float)
            )
            y = t.peak20.to_numpy()[:, None] >= np.array([0.05, 0.07, 0.10, 0.15, 0.20])
            d.loc[test, key] = fit(x, y.astype(float), z)[:, 1]
            if key == "logit":
                # Similarity to 24 past examples. Train-only scaling and labels.
                landmarks = x[np.linspace(0, len(x) - 1, 24, dtype=int)]

                def kernel(v):
                    return np.exp(
                        -np.maximum(
                            0,
                            (v * v).sum(1)[:, None]
                            + (landmarks * landmarks).sum(1)
                            - 2 * v @ landmarks.T,
                        )
                        / (2 * x.shape[1])
                    )

                d.loc[test, "analog"] = fit(kernel(x), y[:, 1:2], kernel(z), False)[
                    :, 0
                ]
    return d


def summary(d):
    out = {
        "picks": len(d),
        "days": d.date.nunique(),
        "complete": d.peak20.count(),
        "fills": d.open20.count(),
    }
    for h in [15, 20]:
        x = d["peak" + str(h)].dropna()
        for t in [3, 5, 7, 10, 15, 20]:
            out[f"h{h}_{t}"] = (x >= t / 100).mean()
    for k in ["mae", "peak20", "gap", "stopFirst"]:
        out[k] = d[k].mean()
    out["winner_mae"] = d.loc[d.peak20 >= 0.07, "mae"].mean()
    out["down5"] = (d.mae.dropna() <= -0.05).mean()
    for k in ["open20", "close20"]:
        for cost in [30, 60, 100]:
            out[k + "net" + str(cost)] = d[k].mean() - cost / 10000
    out["clipped"] = d.open20.clip(-0.25, 0.25).mean() - 0.006
    out["median"] = d.open20.median() - 0.006
    out["mean_sd"] = (d.open20.mean() - 0.006) / d.open20.std()
    return out


def run():
    s = pd.read_parquet(CACHE / "sf_sectors.parquet")
    dates = pd.DatetimeIndex(s.date.unique()).sort_values()
    end = dates[-21]
    print("Last mature", end, flush=True)
    s["symbol"] = s.sector
    s["entry"] = s.fwdRank.gt(0.75).where(s.fwd.notna())
    s["accBreadth"] = s.accelRank + s.diffusionRank
    sectors = []
    results = []
    buckets = []
    features = []
    cal = []
    ledger = []
    for period, start, stop in [
        ("validation", "2026-01-01", "2026-06-30"),
        ("later", "2026-07-01", end),
    ]:
        test = s[s.date.between(start, stop)]
        for pool, t in [
            ("all", test),
            ("outside", test[test.ex20Rank <= 0.75]),
            ("leading", test[test.ex20Rank > 0.75]),
        ]:
            for k in [
                "m20",
                "m5",
                "accel",
                "breadth",
                "diffusion",
                "participation",
                "rankChange",
                "accBreadth",
                "strength",
                "residual",
                "resilience",
                "liquid20",
                "median20",
                "trim20",
                "capped20",
            ]:
                z = top(t, k)
                sectors.append(
                    dict(
                        period=period,
                        pool=pool,
                        model=k,
                        n=len(z),
                        observed=z.fwd.count(),
                        future_top=z.entry.mean(),
                        excess=z.excess.mean(),
                        forward=z.fwd.mean(),
                        breadth_gain=z.breadth_change.mean(),
                    )
                )
    pd.DataFrame(sectors).to_csv(OUT / "sector.csv", index=False)
    d = pd.read_parquet(CACHE / "sf_stocks.parquet")
    d = d[d.date >= "2025-01-01"].merge(
        s[
            [
                "date",
                "sector",
                "strength",
                "diffusion",
                "ex20Rank",
                "regime",
                "state",
                "rankChange",
            ]
        ],
        on=["date", "sector"],
        validate="many_to_one",
    )
    d = scores(d.replace([np.inf, -np.inf], np.nan))
    d["transmission"] = (
        d.recovery.where(d.priorLeader > 0.9)
        .groupby([d.date, d.sector])
        .transform("mean")
    )
    d["within"] = d.groupby(["date", "sector"]).leader.rank(pct=True)
    d["activated"] = d.rs3.gt(0) & d.vol.gt(1) & d.diffusion.gt(0)
    d["support"] = d.strength.ge(0.70)
    pools = {
        "continuation": (d.impulse >= 0.10) & (d.pullback >= -0.15) & (d.pullback <= 0),
        "reversal": (d["drop"] <= -0.15) & (d.recovery > 0),
        "shadow": (d.lag > 0.03) & (d.priorLeader <= 0.9) & (d.ex20Rank > 0.75),
        "leader": d.leader.notna(),
    }
    cols = [
        "impulse",
        "tight2",
        "tight3",
        "tight5",
        "retention",
        "dry",
        "lag",
        "rs3",
        "recovery",
        "downside",
        "vol",
        "delivery",
        "strength",
        "diffusion",
        "transmission",
        "rankChange",
    ]
    latest = []
    for name, mask in pools.items():
        z = d[mask].copy()
        z["base"] = z[name]
        z["combined"] = z.groupby("date").base.rank(pct=True) * 0.5 + 0.5 * z.strength
        z["sector_first"] = z.base.where(z.support)
        z["sector_rank"] = z.groupby(["date", "sector"]).base.rank(pct=True)
        z["hierarchy"] = z.sector_rank + z.strength
        if name == "shadow":
            z["activation"] = z.shadow.where(z.activated)
            z["transmitted"] = z.shadow.where(z.transmission > 0)
        latest.append(
            top(z[z.date == dates[-1]], "combined", 100).assign(strategy=name)
        )
        z = z[z.date <= end]
        if name != "leader":
            z = predict(z, cols, dates)
        for period, start, stop in [
            ("validation", "2026-01-01", "2026-06-30"),
            ("later", "2026-07-01", end),
        ]:
            t = z[z.date.between(start, stop)]
            for k in cols:
                x = t[["date", k, "peak20", "open20"]].dropna()
                q = x.groupby("date")[k].rank(pct=True)
                features.append(
                    dict(
                        strategy=name,
                        period=period,
                        feature=k,
                        n=len(x),
                        hit_spread=(x.peak20[q > 0.8] >= 0.07).mean()
                        - (x.peak20[q <= 0.2] >= 0.07).mean(),
                        return_spread=x.open20[q > 0.8].mean()
                        - x.open20[q <= 0.2].mean(),
                    )
                )
            for k, edges in {
                "impulse": [0.10, 0.15, 0.20, 0.30],
                "retention": [0.5, 0.7, 0.9],
                "tight2": [0.03, 0.05],
                "tight3": [0.03, 0.05],
                "tight5": [0.03, 0.05],
                "dry": [0.7, 1],
                "support": [0.5],
                "activated": [0.5],
                "transmission": [0],
                "regime": [0.5],
            }.items():
                for group, a in t.groupby(
                    pd.cut(t[k].astype(float), [-np.inf, *edges, np.inf]), observed=True
                ):
                    buckets.append(
                        dict(
                            period=period,
                            strategy=name,
                            feature=k,
                            band=str(group),
                            **summary(a),
                        )
                    )
            for key in ["logit", "rolling"]:
                if key not in t:
                    continue
                x = t.dropna(subset=[key, "peak20"])
                for band, u in x.groupby(
                    pd.cut(x[key], np.linspace(0, 1, 11), include_lowest=True),
                    observed=True,
                ):
                    y = (u.peak20 >= 0.07).astype(float)
                    cal.append(
                        dict(
                            period=period,
                            strategy=name,
                            model=key,
                            band=str(band),
                            n=len(u),
                            predicted=u[key].mean(),
                            observed=y.mean(),
                            brier=((u[key] - y) ** 2).mean(),
                        )
                    )
            baseline = top(t, "v32").groupby("date").open20.mean()
            for key in [
                "all",
                "v32",
                "base",
                "combined",
                "sector_first",
                "hierarchy",
                "logit",
                "rolling",
                "analog",
            ] + (["lag", "activation", "transmitted"] if name == "shadow" else []):
                if key != "all" and key not in t:
                    continue
                x = t if key == "all" else top(t, key)
                diff = x.groupby("date").open20.mean() - baseline
                lo, hi = interval(diff)
                results.append(
                    dict(
                        strategy=name,
                        period=period,
                        model=key,
                        delta=diff.mean(),
                        lower=lo,
                        upper=hi,
                        **summary(x),
                    )
                )
                if key != "all":
                    ledger.append(
                        x[
                            [
                                "date",
                                "symbol",
                                "sector",
                                "peak15",
                                "peak20",
                                "mae",
                                "open20",
                            ]
                        ].assign(strategy=name, model=key)
                    )
        print(name, len(z), flush=True)
    for key, rows in [
        ("stock", results),
        ("bands", buckets),
        ("features", features),
        ("calibration", cal),
    ]:
        pd.DataFrame(rows).to_csv(
            OUT / (key + ".csv"), index=False, float_format="%.7g"
        )
    pd.concat(ledger).to_parquet(CACHE / "sf_ledger.parquet")
    pd.concat(latest).to_csv(OUT / "latest.csv", index=False, float_format="%.5g")


if __name__ == "__main__":
    run()
