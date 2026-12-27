from pathlib import Path
from statistics import NormalDist
import os
import numpy as np
import pandas as pd
from research.sf02.sources import D, CACHE

OUT = Path(__file__).parent
WORK = CACHE / "sf03"
WORK.mkdir(exist_ok=True)
END = pd.Timestamp("2026-09-30")
START = pd.Timestamp("2025-07-01")
FENCE = pd.Timestamp("2027-01-01")
WINDOWS = {
    "all": ("2025-07-01", "2026-09-30"),
    "early": ("2025-07-01", "2025-12-31"),
    "later": ("2026-01-01", "2026-09-30"),
}


def save(name, rows):
    pd.DataFrame(rows).to_csv(OUT / (name + ".csv"), index=False, float_format="%.8g")


def paired(x, block=20):
    x = x.dropna().to_numpy(dtype=float)
    n = len(x)
    if n < 60:
        return {"n": n}
    rng = np.random.default_rng(3103)
    ix = rng.integers(0, n, (4999, (n + block - 1) // block, 1))
    boot = x[((ix + np.arange(block)) % n).reshape(len(ix), -1)[:, :n]].mean(1)
    se = boot.std(ddof=1)
    low, high = np.quantile(boot, [0.025, 0.975])
    z = NormalDist().inv_cdf(1 - 0.05 / 8) + NormalDist().inv_cdf(0.8)
    return dict(
        n=n,
        delta=x.mean(),
        low=low,
        high=high,
        se=se,
        neff=min(n, x.var(ddof=1) / se**2) if se else np.nan,
        mde=z * se,
        p=(1 + (abs(boot - x.mean()) >= abs(x.mean())).sum()) / 5000,
    )


def holm(p):
    x = p.sort_values()
    return (x * np.arange(len(x), 0, -1)).cummax().clip(upper=1).reindex(p.index)


def audit():
    root = OUT.parent / "sf02"
    r = pd.read_csv(root / "ranking.csv")
    cols = [
        "delta",
        "low",
        "high",
        "p",
        "q",
        "open60bp",
        "open100bp",
        "hit7",
        "mean_sd",
    ]
    x = r[r.p.notna()].pivot(index=["strategy", "model"], columns="period", values=cols)
    x.columns = ["_".join(c) for c in x.columns]
    x["sign_change"] = x.delta_early * x.delta_later < 0
    x["later_approx_mde"] = (
        (x.high_later - x.low_later)
        / 3.92
        * (NormalDist().inv_cdf(1 - 0.025 / 77) + 0.842)
    )
    assert len(x) == 77
    save("audit77", x.reset_index())
    ic = pd.read_csv(root / "feature_ic.csv").pivot(
        index=["strategy", "feature"], columns="period", values=["IC", "q"]
    )
    ic.columns = ["_".join(c) for c in ic.columns]
    ic["same_sign_floor"] = np.where(
        ic.IC_early * ic.IC_later > 0,
        np.minimum(ic.IC_early.abs(), ic.IC_later.abs()),
        0,
    )
    save(
        "prior_features",
        ic.sort_values("same_sign_floor", ascending=False).reset_index(),
    )
    p = pd.read_parquet(D / "ledger.parquet")
    power = []
    for strategy, k in [("continuation", "H"), ("reversal", "G"), ("shadow", "I")]:
        t = (
            p[(p.strategy == strategy) & (p.date < "2026-01-01")]
            .groupby(["date", "model"])
            .exit20.mean()
            .unstack()
        )
        power.append(
            dict(family=strategy, proxy=k + " vs A, 20d", **paired(t[k] - t.A))
        )
    s = pd.read_parquet(D / "sectors.parquet")
    s = s[s.date.between("2025-07-01", "2025-12-31") & s.mom20.le(0.75)]

    def leader(k):
        return (
            s.sort_values(k, ascending=False)
            .groupby("date")
            .head(3)
            .groupby("date")
            .forward5.mean()
        )

    power.append(
        dict(
            family="sector",
            proxy="SF02 emerging vs momentum, 5d",
            **paired(leader("emerging") - leader("mom20"))
        )
    )
    save("planning", power)
    print(
        "sign changes", x.sign_change.sum(), "median MDE", x.later_approx_mde.median()
    )
    for a in power:
        print(a["family"], round(a["neff"], 1), round(a["mde"] * 100, 2))


if __name__ == "__main__":
    audit()
