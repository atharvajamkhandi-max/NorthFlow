"""Summarize saved folds and availability without running new models."""

from .prepare import W, ROOT, save, KEY
from .walk import JOBS, folder, dates
import numpy as np
import pandas as pd
import shutil


def learning():
    df = pd.read_csv(ROOT / "folds.csv")
    rows = []
    for (k, m), q in df.groupby(["pool", "model"]):
        q = q.sort_values("fold").set_index("fold")
        ref = df[(df.pool == k) & (df.model == "frozen")].set_index("fold").loc[q.index]
        for half, period in zip(["early", "late"], np.array_split(q.index, 2)):
            a = q.loc[period]
            b = ref.loc[period]
            rec = dict(
                pool=k,
                model=m,
                half=half,
                start=period[0],
                end=period[-1],
                months=len(a),
                netSD=a.net.std(),
                priorSD=b.net.std(),
                betterMonths=(a.net > b.net).sum(),
            )
            for f in [
                "accuracy",
                "brier",
                "maeForecast",
                "net",
                "riskBrier",
                "portfolio",
            ]:
                rec[f] = a[f].mean()
                rec[f + "Gap"] = (a[f] - b[f]).mean()
            rows.append(rec)
    results = pd.DataFrame(rows)
    save("learning", results)
    for k in ["sector", "sector3"]:
        shutil.copyfile(folder(k) / "leadership.csv", ROOT / f"leadership{JOBS[k]}.csv")
    print(
        results.query(
            "pool in ['sector','continuation','shadow'] and model in ['expanding','decay']"
        )[
            [
                "pool",
                "model",
                "half",
                "months",
                "netSD",
                "priorSD",
                "betterMonths",
                "accuracyGap",
                "brierGap",
                "netGap",
            ]
        ]
        .round(4)
        .to_string(index=False)
    )


def gaps():
    cal = dates()
    stats = []
    for year in range(2010, 2027):
        raw = pd.read_parquet(W / f"raw{year}.parquet", columns=KEY)
        assert pd.MultiIndex.from_frame(raw).is_monotonic_increasing
        raw["pos"] = cal.get_indexer(raw.date)
        d = raw.groupby("symbol").pos.agg(["min", "max", "size"])
        gaps = d["max"] - d["min"] + 1 - d["size"]
        stats.append(
            dict(
                year=year,
                names=len(d),
                symbolsWithGaps=(gaps > 0).sum(),
                unobservedInsideYear=int(gaps.sum()),
                bars=len(raw),
            )
        )
    save("gaps", pd.DataFrame(stats))
    print(sum(r["unobservedInsideYear"] for r in stats), "internal absences")


if __name__ == "__main__":
    learning()
    gaps()
