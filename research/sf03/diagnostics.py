"""Post-lock diagnostics, never a selection or live forecast."""

from .stats import WORK, save, WINDOWS, paired, OUT
from .trades import sleeve
from .stocks import HORIZONS
import numpy as np
import pandas as pd


def run():
    choices = pd.read_parquet(WORK / "selections.parquet")
    p = pd.read_parquet(WORK / "paths.parquet")
    assert len(p) == len(p[["date", "symbol"]].drop_duplicates())
    d = choices.merge(p, on=["date", "pos", "symbol"], validate="many_to_one")
    checks = []
    summary = []
    for k, h in HORIZONS.items():
        z = pd.read_parquet(WORK / (k + ".parquet"))
        target = z["exit" + str(h)]
        q = z.assign(outcome=target - 0.006)
        if k == "continuation":
            groups = {
                "Impulse": pd.cut(q.impulse, [0, 0.1, 0.15, 0.2, 0.3, np.inf]),
                "Exhaustion": q.exhausted,
                "Tight 2D": q.range2 <= 0.05,
                "Tight 3D": q.range3 <= 0.05,
                "Tight 5D": q.range5 <= 0.05,
                "Renewed volume": q.renewed,
                "Retention": pd.cut(q.retQuality, [-np.inf, 0.5, 0.7, 0.9, np.inf]),
                "Narrow range": q.nr.ge(3),
            }
        elif k == "shadow":
            groups = {
                "Activated": q.activated,
                "Closing gap": q.closure.gt(0),
                "Residual improvement": q.residAccel.gt(0),
                "Broadening": q.broadening.gt(0.75),
            }
        else:
            groups = {
                "Higher lows": q.higherLow.gt(0),
                "Slope improving": q.speed.gt(0),
                "Reduced selling": q.pressure.gt(0),
                "Residual improvement": q.residAccel.gt(0),
                "Downside contraction": q.downside.lt(1),
            }
        for group, lbl in groups.items():
            for tag, t in q.groupby(lbl, observed=True):
                summary.append(
                    dict(
                        strategy=k,
                        field=group,
                        level=str(tag),
                        signals=len(t),
                        net=t.outcome.mean(),
                        positive=t.outcome.dropna().gt(0).mean(),
                    )
                )
        for name, s in d[d.strategy == k].groupby("model"):
            x = s.groupby("date")["net" + str(h)].mean()
            checks.append(dict(strategy=k, model=name, **paired(x)))
    save("cohorts", summary)
    save("absolute_ci", checks)
    extra = []
    for (k, m), a in d[d.strategy.isin(["legacy", "continuation"])].groupby(
        ["strategy", "model"]
    ):
        for n in [5, 10, 20]:
            z = a.assign(net=a["net" + str(n)])
            by_day = z.groupby("date").net.mean()
            extra.append(
                dict(
                    strategy=k,
                    model=m,
                    h=n,
                    net=z.net.mean(),
                    early=z[z.date.dt.year == 2025].net.mean(),
                    later=z[z.date.dt.year == 2026].net.mean(),
                    **paired(by_day),
                    **sleeve(z, n)
                )
            )
    save("continuation_risk", extra)
    # Distinguish short-lived bounces from sustained price recovery.
    x = d[(d.strategy == "reversal") & d.model.isin(["A", "SF02", "sf03"])]
    rows = []
    for model, a in x.groupby("model"):
        valid = a.dropna(subset=["net5", "net10", "net20"])
        pos = valid.net5 > 0
        rows.append(
            dict(
                model=model,
                complete=len(valid),
                profitable5=int(pos.sum()),
                retained10=(valid[pos].net10 > 0).mean(),
                retained20=(valid[pos].net20 > 0).mean(),
                positive_all=((valid.net20 > 0) & (valid.net10 > 0) & pos).mean(),
            )
        )
    save("recovery", rows)


if __name__ == "__main__":
    run()
