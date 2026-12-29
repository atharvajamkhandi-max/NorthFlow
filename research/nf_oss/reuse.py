# Reused from b7f24b6 SF03 stats.py and SF04 library.py.
from statistics import NormalDist
import numpy as np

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
