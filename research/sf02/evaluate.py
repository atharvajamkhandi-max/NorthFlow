"""Paired chronological evaluation. All reported fractions use unit scale."""

import numpy as np
import pandas as pd
from .models import D, OUT, STRATS, HITS, RISK, STRUCT, SECTOR, FLOW, LAGS


def block(delta, n=20):
    x = delta.dropna().to_numpy()
    if len(x) < 2 * n:
        return [np.nan] * 3
    rng = np.random.default_rng(824)
    starts = rng.integers(len(x), size=(1999, int(np.ceil(len(x) / n)), 1))
    draws = x[((starts + np.arange(n)) % len(x)).reshape(1999, -1)[:, : len(x)]].mean(
        axis=1
    )
    p = (1 + (np.abs(draws - x.mean()) >= abs(x.mean())).sum()) / 2000
    return *np.quantile(draws, [0.025, 0.975]), p


def adjust(p):
    a = p.dropna().sort_values()
    return (
        (a * len(a) / np.arange(1, len(a) + 1))
        .iloc[::-1]
        .cummin()
        .clip(upper=1)
        .reindex(p.index)
    )


def top(d, k, n=5):
    return (
        d.dropna(subset=[k])
        .sort_values(["date", k, "symbol"], ascending=[True, False, True])
        .groupby("date")
        .head(n)
    )


def stats(x):
    v = x.exit20.dropna() - 0.006
    peak = x.peak20.dropna()
    return dict(
        picks=len(x),
        days=x.date.nunique(),
        filled=len(v),
        complete=len(peak),
        hit5_15=x.peak15.dropna().ge(0.05).mean(),
        hit7_15=x.peak15.dropna().ge(0.07).mean(),
        **{"hit" + str(int(100 * t)): peak.ge(t).mean() for t in HITS},
        touch7_floor=x.peak20.ge(0.07).mean(),
        touch7_ceiling=x.peak20.fillna(1).ge(0.07).mean(),
        close7=x.finish.dropna().ge(0.07).mean(),
        adverse=x.mae.mean(),
        open30bp=x.exit20.mean() - 0.003,
        open60bp=v.mean(),
        open100bp=x.exit20.mean() - 0.01,
        close60bp=x.delayed.mean() - 0.006,
        positive=v.gt(0).mean(),
        median=v.median(),
        profit_factor=v[v > 0].sum() / max(1e-12, -v[v < 0].sum()),
        mean_sd=v.mean() / max(1e-12, v.std()),
        downside=v.quantile(0.1),
        aligned=x.agree.mean(),
        matched=x.confirmed.mean(),
    )


def sector_eval():
    s = pd.read_parquet(D / "sectors.parquet")
    s["symbol"] = s.sector
    rows = []
    for period, dates in [
        ("early", ("2025-07-01", "2025-12-31")),
        ("later", ("2026-01-01", "2026-09-30")),
    ]:
        t = s[s.date.between(*dates)]
        for pool, x in [
            ("all", t),
            ("outside", t[t.mom20 <= 0.75]),
            ("leading", t[t.mom20 > 0.75]),
        ]:
            for k in [
                c
                for c in t
                if c not in ["date", "sector", "symbol", "leader20"]
                and not c.startswith("forward")
            ]:
                a = top(x, k, 3)
                rows.append(
                    dict(
                        period=period,
                        pool=pool,
                        feature=k,
                        picks=len(a),
                        observed=a.leader20.count(),
                        future_top=a.leader20.dropna().gt(0.75).mean(),
                        **{
                            col: a[col].mean() for col in a if col.startswith("forward")
                        },
                    )
                )
    pd.DataFrame(rows).to_csv(OUT / "sector_tests.csv", index=False)


def run():
    s = pd.read_parquet(D / "scores.parquet")
    assert "touch3" in s.columns
    results = []
    features = []
    cal = []
    sweep = []
    ledger = []
    sensitivity = []
    for (strategy, early), d in s.groupby(["strategy", s.date.lt("2026-01-01")]):
        meta = dict(strategy=strategy, period="early" if early else "later")
        keys = list("ABCDEFGHIJKM") + [
            "independent",
            "joint",
            "no_flow",
            "no_risk",
            "no_structure",
            "placebo",
        ]
        if strategy != "combined":
            keys += ["L", "p7"]
            for t in HITS:
                k = "p" + str(round(100 * t))
                a = d.dropna(subset=[k, "peak20"])
                y = a.peak20.ge(t).astype(float)
                prob = a[k].clip(0.00001, 0.99999)
                gap = (prob - y).groupby(
                    pd.cut(prob, np.arange(11) / 10), observed=True
                )
                precision = y.loc[prob.nlargest(max(1, len(a) // 10)).index].mean()
                cal.append(
                    dict(
                        **meta,
                        target=t,
                        n=len(a),
                        rate=y.mean(),
                        forecast=prob.mean(),
                        brier=((prob - y) ** 2).mean(),
                        reference=y.var(ddof=0),
                        logloss=-(y * np.log(prob) + (1 - y) * np.log(1 - prob)).mean(),
                        ece=(gap.mean().abs() * gap.size()).sum() / len(a),
                        top_decile=precision,
                    )
                )
        keys += dict(continuation=["H_guard"], shadow=["laggard", "I_active"]).get(
            strategy, []
        )
        base = top(d, "A").groupby("date").exit20.mean()
        for k in keys + ["pool"]:
            a = d if k == "pool" else top(d, k)
            delta = a.groupby("date").exit20.mean() - base
            lo, hi, p = block(delta)
            results.append(
                dict(
                    **meta,
                    model=k,
                    **stats(a),
                    paired=delta.count(),
                    delta=delta.mean(),
                    low=lo,
                    high=hi,
                    p=p if k not in ["A", "pool"] else np.nan,
                )
            )
            if k != "pool":
                ledger.append(
                    a[
                        ["date", "sector", "symbol", "exit20", "peak20", "mae", "pos"]
                    ].assign(model=k, strategy=strategy)
                )
            if k in ["K", "A", "H", "G", "I", "J", "M", "joint", "independent"]:
                for n in [1, 3, 5, 7, 10, 15, 20, 30]:
                    # End the 30-session evaluation 10 sessions earlier.
                    dates = a.pos <= s.pos.max() + 20 - n
                    v = a.loc[dates, "exit" + str(n)].dropna()
                    sweep.append(
                        dict(
                            **meta,
                            model=k,
                            horizon=n,
                            signals=int(dates.sum()),
                            filled=len(v),
                            net=v.mean() - 0.006,
                            positive=(v > 0.006).mean(),
                        )
                    )
                for check, x in [
                    ("cross_fund", d[d.confirmed.eq(True)]),
                    ("NorthFlow", d[d.agree]),
                    ("top10", d),
                    (
                        "excluding_financials",
                        d[~d.sector.isin(["Banking", "Financials"])],
                    ),
                ]:
                    a2 = top(x, k, 10 if check == "top10" else 5)
                    sensitivity.append(
                        dict(
                            **meta,
                            model=k,
                            check=check,
                            n=len(a2),
                            net=a2.exit20.mean() - 0.006,
                        )
                    )
        if strategy == "combined":
            continue
        cols = (
            RISK
            + STRUCT
            + SECTOR
            + FLOW
            + LAGS
            + [
                "range4",
                "range7",
                "range10",
                "range15",
                "renewed",
                "activated",
                "exhausted",
            ]
            + ["prior" + str(n) for n in [2, 3, 5, 7, 10, 15, 30]]
        )
        ranks = d[cols + ["exit20", "date"]].groupby("date").rank(pct=True)
        for k in cols:
            valid = ranks[k].notna() & ranks.exit20.notna()
            z = ranks[valid]
            x, y = z[k], z.exit20
            g = d.loc[valid, "date"]
            x = x - x.groupby(g).transform("mean")
            y = y - y.groupby(g).transform("mean")
            ic = (x * y).groupby(g).sum() / np.sqrt(
                (x * x).groupby(g).sum() * (y * y).groupby(g).sum()
            )
            lo, hi, p = block(ic)
            features.append(
                dict(
                    **meta, feature=k, n=ic.count(), IC=ic.mean(), low=lo, high=hi, p=p
                )
            )
        print(meta, flush=True)
    for name, rows in [
        ("ranking", results),
        ("horizon", sweep),
        ("calibration", cal),
        ("feature_ic", features),
        ("sensitivity", sensitivity),
    ]:
        table = pd.DataFrame(rows)
        if "p" in table:
            table["q"] = table.groupby("period").p.transform(adjust)
        table.to_csv(OUT / (name + ".csv"), index=False, float_format="%.7g")
    pd.concat(ledger).to_parquet(D / "ledger.parquet")
    sector_eval()


if __name__ == "__main__":
    run()
