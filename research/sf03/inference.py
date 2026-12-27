from .stats import WORK, OUT, paired, holm, save, WINDOWS
from .stocks import HORIZONS
import numpy as np
import pandas as pd


def run():
    s = pd.read_parquet(WORK / "sector_daily.parquet")
    x = s.query("pool=='outside' and dataset=='dated'").pivot(
        index="date", columns="model", values="f5"
    )
    y = pd.read_parquet(WORK / "daily.parquet")
    pairs = {"sector": (x.emerging, x.momentum)}
    for k, h in HORIZONS.items():
        a = y[(y.strategy == k) & (y.h == h)].pivot(
            index="date", columns="model", values="net"
        )
        pairs[k] = (a.sf03, a.SF02)
    records = []
    for strategy, (a, b) in pairs.items():
        for period, span in WINDOWS.items():
            t = pd.concat([a, b], axis=1).loc[slice(*span)].dropna()
            for n in ([10, 20, 30] if period == "all" else [20]):
                z = t.iloc[:, 0] - t.iloc[:, 1]
                records.append(
                    dict(
                        strategy=strategy,
                        period=period,
                        block=n,
                        model=t.iloc[:, 0].mean(),
                        reference=t.iloc[:, 1].mean(),
                        **paired(z, n)
                    )
                )
    tab = pd.DataFrame(records)
    primary = tab.period.eq("all") & tab.block.eq(20)
    assert primary.sum() == 4 and tab.loc[primary, "p"].notna().all()
    tab.loc[primary, "holm"] = holm(tab.loc[primary, "p"])
    save("primary", tab)
    print(
        tab[primary][["strategy", "delta", "low", "high", "holm"]].to_string(
            index=False
        )
    )
    # Group ablations are descriptive; calculate all on the common dates.
    report = []
    for strategy, h in HORIZONS.items():
        a = y[(y.strategy == strategy) & (y.h == h)].pivot(
            index="date", columns="model", values="net"
        )
        for model in a:
            if model == "sf03":
                continue
            report.append(
                dict(strategy=strategy, comparison=model, **paired(a.sf03 - a[model]))
            )
    save("contrasts", report)
    # Original period and open cost metrics, same OHLCV paths. No new model fit.
    ledger = pd.read_parquet(WORK / "selections.parquet")
    paths = pd.read_parquet(WORK / "paths.parquet")
    a = ledger.merge(paths, on=["date", "pos", "symbol"], validate="many_to_one")
    hold = []
    for (strategy, model), g in a.groupby(["strategy", "model"]):
        for h in [1, 3, 5, 7, 10, 15, 20]:
            net = g["net" + str(h)].dropna()
            hold.append(
                dict(
                    strategy=strategy,
                    model=model,
                    h=h,
                    fills=len(net),
                    net=net.mean(),
                    per_day=net.mean() / h,
                    positive=(net > 0).mean(),
                )
            )
    save("holding", hold)
    # Is the spread a linear association or just the extreme ranks?
    stats = []
    for k, h in HORIZONS.items():
        d = pd.read_parquet(WORK / (k + ".parquet"))
        fields = {
            "continuation": [
                "impulseQ",
                "compression",
                "baseFlow",
                "relative",
                "exhausted",
                "nr",
                "dry",
                "retQuality",
                "pullback",
                "delivery_percentage",
                "range2",
                "range3",
                "range5",
                "higherLow",
                "effImpulse",
            ],
            "reversal": [
                "divergent",
                "structure",
                "turn",
                "support",
                "speed",
                "downside",
                "pressure",
                "divergence",
                "higherLow",
                "residAccel",
            ],
            "shadow": [
                "gapQ",
                "closing",
                "independentMove",
                "activation",
                "residGap",
                "gap",
                "closure",
                "gapAccel",
                "transfer",
                "turnsurge",
                "residAccel",
                "spa",
            ],
        }[k]
        for field in fields + [
            "sectorSignal",
            "emerging_y",
            "change",
            "sf03",
            "standalone",
            "SF02",
        ]:
            col = d.groupby("date")[field].rank(pct=True)
            ret = d["exit" + str(h)]
            high = ret[col > 0.8].groupby(d.date).mean()
            low = ret[col <= 0.2].groupby(d.date).mean()
            delta = high - low
            stats.append(
                dict(
                    strategy=k,
                    feature=field,
                    n=delta.count(),
                    spread=delta.mean(),
                    early=delta[delta.index.year == 2025].mean(),
                    later=delta[delta.index.year == 2026].mean(),
                )
            )
    save("stock_features", stats)


if __name__ == "__main__":
    run()
