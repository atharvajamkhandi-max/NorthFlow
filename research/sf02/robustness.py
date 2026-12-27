"""Secondary diagnostics only. These are not new independent holdouts."""

import pandas as pd
import numpy as np
from .sources import D, OUT
from .evaluate import top


def run():
    data = pd.read_parquet(D / "scores.parquet")
    tests = []
    classes = []
    candidates = []
    for (strategy, early), x in data.groupby(["strategy", data.date.lt("2026-01-01")]):
        period = "early" if early else "later"
        names = sorted(x.sector.unique())
        for k in ("A", "H", "K", "M"):
            order = x.sort_values(["date", k, "symbol"], ascending=[True, False, True])
            for omitted in names:
                v = order[order.sector != omitted].groupby("date").head(5)
                tests.append(
                    [
                        period,
                        strategy,
                        k,
                        omitted,
                        len(v),
                        v.exit20.count(),
                        v.exit20.mean() - 0.006,
                    ]
                )
            for key, z in [
                ("by_sector_1", order.groupby(["date", "sector"]).head(1)),
                ("by_sector_3", order.groupby(["date", "sector"]).head(3)),
                ("by_sector_5", order.groupby(["date", "sector"]).head(5)),
                ("top20", order.groupby("date").head(20)),
                ("top30", order.groupby("date").head(30)),
                (
                    "strict",
                    order[order.agree & order.confirmed.eq(True)]
                    .groupby("date")
                    .head(5),
                ),
            ]:
                classes.append(
                    [
                        period,
                        strategy,
                        k,
                        key,
                        len(z),
                        z.exit20.mean() - 0.006,
                        z.peak20.dropna().ge(0.07).mean(),
                    ]
                )
        if strategy == "continuation":
            for base in [2, 3, 4, 5, 7, 10, 15]:
                for n in [2, 3, 5, 7, 10, 15, 20, 30]:
                    # These describe fixed lookback slices inside the locked 20D cohort.
                    imp = x["impulse" if n == 20 else "prior" + str(n)]
                    tight = x["range" + str(base)] <= 0.05
                    labels = pd.cut(
                        imp, [-np.inf, 0, 0.05, 0.10, 0.15, 0.20, 0.30, np.inf]
                    )
                    tab = x.groupby([labels, tight], observed=True).agg(
                        signals=("symbol", "size"),
                        hits=("peak20", lambda v: v.dropna().ge(0.07).mean()),
                        gross=("exit20", "mean"),
                    )
                    for (group, b), r in tab.iterrows():
                        candidates.append(
                            [
                                period,
                                base,
                                n,
                                str(group),
                                b,
                                r.signals,
                                r.hits,
                                r.gross - 0.006,
                            ]
                        )
    pd.DataFrame(
        tests, columns="period strategy model omitted picks fills net".split()
    ).to_csv(OUT / "jackknife.csv", index=False)
    pd.DataFrame(
        classes, columns="period strategy model test picks net hit7".split()
    ).to_csv(OUT / "coverage.csv", index=False)
    pd.DataFrame(
        candidates,
        columns="period base impulse_sessions cohort range_le_5 picks hit7 net".split(),
    ).to_csv(OUT / "bases.csv", index=False)
    # Pull-through of cross-fund support and static mapping divergence.
    h = pd.read_parquet(
        D / "bars.parquet", columns=["date", "symbol", "industry", "confirmed"]
    )
    m = pd.read_csv(
        OUT.parent / "sector_first/classification.csv",
        usecols=["symbol", "macro_sector"],
    )
    h = h[h.industry.notna()].merge(m, how="left", on="symbol")
    h["month"] = h.date.dt.to_period("M")
    h = h.drop_duplicates(["month", "symbol"], keep="last")
    h.groupby(["industry", "macro_sector"], dropna=False).agg(
        symbols=("symbol", "nunique"),
        months=("month", "size"),
        cross=("confirmed", "sum"),
    ).to_csv(OUT / "mapping_overlap.csv")


if __name__ == "__main__":
    run()
