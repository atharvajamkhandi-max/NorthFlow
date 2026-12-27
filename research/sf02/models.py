"""SF02 comparable ranking experiments. Freeze all designs before the later comparison."""

from .sources import D, OUT
from research.sector_first.fit import standardize, fit
import numpy as np
import pandas as pd

SECTOR = "strength emerging accel breadth participation diffusion concentration resilience residual kalman".split()
STRUCT = "impulse retention pullback range2 range3 range5 dry higherLow atr clv wick recovery speed efficiency drop".split()
FLOW = "rs3 closure gap gapAccel spa vol pressure resid residGap residAccel delivery_percentage".split()
RISK = "volatility downside illiquid liquidity ewma parkinson gk rsvol yz".split()
LAGS = ["leader" + str(i) for i in [1, 2, 3, 4, 5, 7, 10]]
ALL = STRUCT + FLOW + RISK + SECTOR
STRATS = ["reversal", "continuation", "shadow"]
HITS = [0.03, 0.05, 0.07, 0.10, 0.15, 0.20]


def design(x):
    z = x.copy()
    z["reversal"] = (z["drop"] <= -0.15) & (z.recovery > 0)
    z["continuation"] = (z.impulse >= 0.1) & z.pullback.between(-0.15, 0)
    z["shadow"] = (z.gap > 0.03) & (z.mom20 > 0.75) & ~z.wasLeader
    z["renewed"] = (z.dry < 0.8) & (z.vol > 1) & (z.spa > 0)
    z["exhausted"] = (
        (z.wick > 0.5).astype(int)
        + (z.clv < 0)
        + (z.rs3 < 0)
        + (z.atr > 1.5)
        + (z.downside > 1.2)
    ) >= 3
    z["activated"] = (z.closure > 0) & (z.rs3 > 0) & (z.residAccel > 0) & (z.spa > 0)
    z["gapQuality"] = -abs(z.gap - 0.07)
    z["retQuality"] = z.retention.clip(0, 1)
    z["readiness"] = -z.pullback.abs()
    z["transfer"] = z[LAGS].mean(axis=1)
    return z


def pct(d):
    return d.groupby("date").rank(pct=True).fillna(0.5)


def rule(d):
    cols = [
        "v32",
        "rs3",
        "speed",
        "downside",
        "higherLow",
        "vol",
        "resid",
        "clv",
        "impulse",
        "retQuality",
        "range3",
        "dry",
        "readiness",
        "gapQuality",
        "gapAccel",
        "transfer",
        "spa",
    ]
    s = pct(d[["date"] + cols])
    d["A"] = s.v32
    for key, k in zip("BCDE", ["strength", "accel", "breadth", "participation"]):
        d[key] = 0.75 * d.A + 0.25 * d[k]
    d["F"] = 0.6 * d.strength + 0.4 * d.groupby(["date", "sector"]).v32.rank(pct=True)
    d["G"] = (
        0.20 * s.rs3
        + 0.15 * s.speed
        + 0.15 * (1 - s.downside)
        + 0.15 * d.accel
        + 0.10 * s.higherLow
        + 0.10 * s.vol
        + 0.10 * s.resid
        + 0.05 * s.clv
    )
    d["H"] = (
        0.2 * s.impulse
        + 0.2 * s.retQuality
        + 0.2 * (1 - s.range3)
        + 0.15 * s.rs3
        + 0.10 * d.strength
        + 0.10 * (1 - s.dry)
        + 0.05 * s.readiness
    )
    d["I"] = (
        0.125 * (d.strength + d.accel)
        + 0.20 * s.rs3
        + 0.15 * s.gapQuality
        + 0.15 * s.gapAccel
        + 0.10 * s.transfer
        + 0.1 * s.spa
        + 0.05 * s.higherLow
    )
    d["J"] = d[["G", "H", "I"]].mean(axis=1)
    d["H_guard"] = d.H - 0.25 * d.exhausted
    d["I_active"] = d.I + 0.25 * d.activated
    d["laggard"] = d.gap.fillna(-1)
    d["placebo"] = np.random.default_rng(958).uniform(size=len(d))


def estimate(x, y, z, ridge=0.1):
    # Huber-like bounded influence via clipped responses and ridge shrinkage.
    return (
        z
        @ np.linalg.solve(
            x.T @ x + np.eye(x.shape[1]) * len(x) * ridge, x.T @ (y - y.mean())
        )
        + y.mean()
    )


def analogue(x, y, dates, z):
    # At most one analogue per session block, with a full 21-session spacing.
    # Mask similarity by time at fold construction, before selection.
    keys = np.unique(dates)[::21]
    dist = []
    score = []
    for k in keys:
        xx = x[dates == k]
        yy = y[dates == k]
        ds = (z * z).sum(axis=1)[:, None] + (xx * xx).sum(axis=1) - 2 * z @ xx.T
        ids = ds.argmin(axis=1)
        dist.append(ds.min(axis=1))
        score.append(yy[ids])
    a = np.stack(dist, axis=1)
    b = np.stack(score, axis=1)
    return np.take_along_axis(b, a.argsort(axis=1)[:, :5], axis=1).mean(axis=1)


def run():
    x = design(pd.read_parquet(D / "features.parquet").sort_values(["date", "symbol"]))
    x = x[x.v32.notna()].copy()
    x["combined"] = x[STRATS].any(axis=1)
    outputs = []
    folds = []
    for strategy in STRATS + ["combined"]:
        d = x[x[strategy]].copy()
        rule(d)
        for start in pd.date_range("2025-07-01", "2026-07-01", freq="QS"):
            test = (d.date >= start) & (d.date < start + pd.DateOffset(months=3))
            if not test.any():
                continue
            pos = d.loc[test, "pos"].min()
            train = d[(d.pos < pos - 22) & d.exit20.notna() & d.peak20.notna()]
            assert train.pos.max() + 20 < pos - 2
            folds.append(
                [strategy, start, len(train), train.date.max(), int(test.sum())]
            )
            cols = ALL + LAGS
            a, b = standardize(
                train[cols].to_numpy(float), d.loc[test, cols].to_numpy(float)
            )
            y = train.exit20.clip(-0.25, 0.25).to_numpy()
            for key, remove in [
                ("independent", SECTOR),
                ("joint", []),
                ("no_flow", FLOW),
                ("no_risk", RISK),
                ("no_structure", STRUCT),
                ("transmission", []),
            ]:
                idx = [
                    cols.index(k)
                    for k in (cols if key == "transmission" else ALL)
                    if k not in remove
                ]
                d.loc[test, key] = estimate(a[:, idx], y, b[:, idx])
            if strategy != "combined":
                X = a[:, : len(ALL)]
                Z = b[:, : len(ALL)]
                prob = fit(
                    X, (train.peak20.to_numpy()[:, None] >= HITS).astype(float), Z
                )
                # Decreasing threshold probabilities. No use of test labels.
                prob = np.minimum.accumulate(prob, axis=1)
                for i, t in enumerate(HITS):
                    d.loc[test, "p" + str(round(100 * t))] = prob[:, i]
                d.loc[test, "analogue"] = analogue(X, y, train.pos.to_numpy(), Z)
        d = d[d.date.between("2025-07-01", "2026-09-30")].copy()
        for key, target in [("joint", "K"), ("transmission", "M")]:
            d[target] = 0.25 * d.strength + 0.75 * d.groupby("date")[key].rank(pct=True)
        if strategy != "combined":
            d["L"] = 0.80 * d.K + 0.2 * d.groupby("date").analogue.rank(pct=True)
        outputs.append(d.assign(strategy=strategy))
        print(strategy, len(d), flush=True)
    pd.DataFrame(
        folds, columns=["strategy", "start", "train", "last_signal", "tested"]
    ).to_csv(OUT / "folds.csv", index=False)
    pd.concat(outputs).to_parquet(D / "scores.parquet")


if __name__ == "__main__":
    run()
