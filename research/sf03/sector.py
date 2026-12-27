"""Forecast sector rank with the fixed designs, and test persistence separately."""

from .panels import H
from .stats import WORK, save, WINDOWS, paired
from research.sector_first.fit import standardize
from research.sf02.models import estimate
import pandas as pd
import numpy as np


def ridge(d):
    fields = [
        k
        for k in [
            "momentum",
            "short",
            "velocity",
            "acceleration",
            "kalman",
            "residual",
            "resilience",
            "change",
            "broadening",
            "activity",
            "diffusion",
            "consistency",
        ]
        if k in d
    ]
    y = d.f5 - d.groupby("date").f5.transform("mean")
    for q in pd.date_range("2025-07-01", "2026-07-01", freq="QS"):
        # 40 calendar days exceeds 20 sessions plus embargo in the research calendar.
        tr = (d.date < q - pd.Timedelta(days=40)) & y.notna()
        te = (d.date >= q) & (d.date < q + pd.DateOffset(months=3))
        a, b = standardize(d.loc[tr, fields].values, d.loc[te, fields].values)
        d.loc[te, "ridge"] = estimate(a, y[tr].clip(-0.2, 0.2).values, b)


def run():
    rows = []
    daily = []
    deletions = []
    for name in ["dated", "industry", "static", "official"]:
        d = (
            pd.read_parquet(WORK / (name + ".parquet"))
            .dropna(subset=["momentum"])
            .sort_values(["date", "sector"])
        )
        ridge(d)
        d = d[d.date.between(*WINDOWS["all"])].copy()
        for h in H:
            d["market" + str(h)] = d.groupby("date")["f" + str(h)].transform("mean")
        d["top"] = d.futureRank.gt(0.75).where(d.futureRank.notna()).astype(float)
        if "breadth" in d:
            d["gain"] = d.futureBreadth - d.breadth
        else:
            d["gain"] = np.nan
        for group, mask in dict(
            outside=d.momentum.le(0.75),
            leaders=d.momentum.gt(0.75),
            all=d.momentum.notna(),
            recovering=d.wasWeak.le(0.25) & d.momentum.gt(0.25),
            broadening=d.get("broadening", d.momentum).gt(0.75),
        ).items():
            if group == "broadening" and "breadth" not in d:
                continue
            a = d[mask]
            cols = [
                k
                for k in a
                if k.startswith("without_")
                or k
                in [
                    "momentum",
                    "short",
                    "velocity",
                    "acceleration",
                    "kalman",
                    "residual",
                    "resilience",
                    "change",
                    "breadth",
                    "broadening",
                    "activity",
                    "diffusion",
                    "consistency",
                    "emerging",
                    "durable",
                    "transition",
                    "price_only",
                    "ridge",
                ]
            ]
            if group != "outside":
                cols = [
                    k
                    for k in cols
                    if k
                    in [
                        "momentum",
                        "short",
                        "durable",
                        "transition",
                        "emerging",
                        "ridge",
                        "breadth",
                    ]
                ]
            ranks = a.groupby("date")[cols].rank(method="first", ascending=False)
            for k in cols:
                chosen = a[ranks[k] <= 3]
                z = chosen[["date", "top", "gain"] + ["f" + str(h) for h in H]].copy()
                for h in H:
                    z["ex" + str(h)] = z["f" + str(h)] - chosen["market" + str(h)]
                g = z.groupby("date").mean()
                daily.append(g.assign(dataset=name, pool=group, model=k).reset_index())
                for period, span in WINDOWS.items():
                    b = g.loc[span[0] : span[1]]
                    rows.append(
                        dict(
                            dataset=name,
                            pool=group,
                            model=k,
                            period=period,
                            days=b.f5.count(),
                            **b.mean().to_dict()
                        )
                    )
            if group == "outside" and name == "dated":
                for omitted in sorted(a.sector.unique()):
                    t = a[a.sector != omitted]

                    def avg(k):
                        return (
                            t[
                                t.groupby("date")[k].rank(
                                    method="first", ascending=False
                                )
                                <= 3
                            ]
                            .groupby("date")
                            .f5.mean()
                        )

                    deletions.append(
                        dict(
                            omitted=omitted,
                            delta=(avg("emerging") - avg("momentum")).mean(),
                        )
                    )
    daily = pd.concat(daily)
    daily.to_parquet(WORK / "sector_daily.parquet")
    save("sectors", rows)
    save("sector_deletions", deletions)
    z = daily.query("pool=='outside' and dataset=='dated'").pivot(
        index="date", columns="model", values="f5"
    )
    print(paired(z.emerging - z.momentum))


if __name__ == "__main__":
    run()
