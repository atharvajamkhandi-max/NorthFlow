"""Summarize existing saved predictions and conditional evidence. No fitting."""

from .library import *


def run():
    p = pd.read_parquet(W / "predictions.parquet")
    d = pd.read_parquet(W / "stocks.parquet")
    g = pd.read_parquet(W / "sectors.parquet")
    rows = []
    for k, a in p.groupby("pool"):
        sector = k == "sector"
        h = 20 if k == "continuation" else 5
        x = a.merge(
            (g if sector else d).drop(columns=["date", "sector", "pos"]),
            on="id",
            validate="one_to_one",
        )
        choices = (
            x.sort_values(["date", "estimate", "id"], ascending=[True, False, True])
            .groupby("date")
            .head(3 if sector else 5)
        )
        passive = (
            (g if sector else d)
            .groupby("date")["f5" if sector else "net" + str(h)]
            .mean()
        )
        for label, z in [("candidates", x), ("trajectory", choices)]:
            s = z[z.y.notna()]
            y = s.y
            extra = {}
            if not sector:
                first = s["hit" + str(h)]
                stop = s["fail" + str(h)]
                for t in [3, 5, 7, 10, 15, 20]:
                    extra["touch" + str(t)] = (s["mfe" + str(h)] >= t / 100).mean()
                extra.update(
                    stop=(stop > 0).mean(),
                    first7=((first > 0) & ((stop == 0) | (first < stop))).mean(),
                    time7=first[first > 0].mean(),
                    timeLoss=stop[stop > 0].mean(),
                )
            rows.append(
                dict(
                    pool=k,
                    group=label,
                    n=len(y),
                    positive=(y > 0).mean(),
                    mean=y.mean(),
                    loss=y[y < 0].mean(),
                    passiveDaily=passive.reindex(a.date.unique()).mean(),
                    vsPassive=(s.groupby("date").y.mean() - passive).mean(),
                    **extra
                )
            )
    save("payoff", pd.DataFrame(rows))
    # Mean pre-event profile by lead versus failed activation.
    take = d[d.reversal | d.shadow | d.continuation].copy()
    take["cohort"] = np.select(
        [take.reversal, take.shadow & take.activated, take.shadow],
        ["Recovery", "Active shadow", "Inactive shadow"],
        "Base 2",
    )
    fields = [
        "downside",
        "higherLow",
        "rs3",
        "residAccel",
        "dry",
        "vol",
        "deliveryRise",
        "drop",
        "speed",
        "breadthLead",
        "industryRS",
        "impulse",
        "retention",
        "atr",
        "pressure",
        "gap",
    ] + ["path" + str(k) for k in [1, 2, 3, 5, 10, 15, 20, 30, 60]]
    save(
        "anatomy",
        take.groupby(["cohort", "outcome"])
        .agg(n=("id", "size"), **{k: (k, "mean") for k in fields})
        .reset_index(),
    )


if __name__ == "__main__":
    run()
