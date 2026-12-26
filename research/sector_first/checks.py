"""Independent path audit and comparison with official banking index."""

from .engine import OUT, CACHE
import numpy as np
import pandas as pd


def run():
    s = pd.read_parquet(CACHE / "sf_sectors.parquet")
    bank = s.query('sector=="BANKING"').set_index("date")
    ref = (
        pd.read_csv("data/overview_indices.csv", parse_dates=["date"])
        .query('index_name=="NIFTY BANK"')
        .sort_values("date")
        .set_index("date")
        .close.pct_change(fill_method=None)
    )
    pairs = (
        bank[["equal", "liquid", "median", "capped", "trim"]]
        .join(ref.rename("official"))
        .dropna()
    )
    pairs.to_csv(OUT / "bank_check.csv")
    print("Official bank overlap", len(pairs), pairs.corr().official.round(3).to_dict())
    d = pd.read_parquet(CACHE / "sf_ledger.parquet")
    p = pd.concat(
        [
            pd.read_parquet(f)
            for f in sorted(
                OUT.parents[1].joinpath("data/chart_history").glob("*.parquet")
            )
        ]
    )
    p = p.drop_duplicates(["date", "symbol"], keep=False)
    x = p.pivot(index="date", columns="symbol", values=["high", "low", "close", "open"])
    i = x.index.get_indexer(d.date)
    j = x.close.columns.get_indexer(d.symbol)
    assert min(i.min(), j.min()) >= 0
    c = x.close.to_numpy()[i, j]
    t = i[:, None] + np.arange(1, 21)
    highs = x.high.to_numpy()[t, j[:, None]] / c[:, None] - 1
    lows = x.low.to_numpy()[t, j[:, None]] / c[:, None] - 1
    close = x.close.to_numpy()[t, j[:, None]] / c[:, None]
    exact = d.peak20.notna()
    assert np.allclose(highs.max(1)[exact], d.peak20[exact])
    hit = highs >= 0.07
    first = hit.argmax(1)
    win = hit.any(1) & exact & np.isfinite(d.mae)
    d["preHitLow"] = np.where(
        win, np.minimum.accumulate(lows, axis=1)[np.arange(len(d)), first], np.nan
    )
    d["timeTo7"] = np.where(win, first + 1, np.nan)
    d["ambiguous"] = np.where(win, lows[np.arange(len(d)), first] <= -0.05, np.nan)
    d["jump"] = np.any(
        abs(close / np.column_stack([np.ones(len(d)), close[:, :-1]]) - 1) > 0.25,
        axis=1,
    )
    d["period"] = np.where(d.date < "2026-07-01", "validation", "later")
    d["netWithoutJumps"] = d.open20.where(~d.jump) - 0.006
    d["lowBoundHit"] = (d.peak20 >= 0.07).astype(float)
    d["upperBoundHit"] = d.lowBoundHit.where(exact, 1.0)
    d.groupby(["period", "strategy", "model"])[
        [
            "preHitLow",
            "timeTo7",
            "ambiguous",
            "jump",
            "netWithoutJumps",
            "lowBoundHit",
            "upperBoundHit",
        ]
    ].mean().to_csv(OUT / "paths.csv")
    print("Checked", exact.sum(), "mature paths")


if __name__ == "__main__":
    run()
