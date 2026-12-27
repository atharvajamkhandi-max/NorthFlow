"""Conservative path-level fill scenarios, fully separate from ranking."""

import numpy as np
import pandas as pd
from .sources import D, OUT


def outcomes(path, entry, exit_price):
    hit, stop = path
    days = np.arange(1, 21)
    first_hit = np.where(hit, days, 21).min(axis=1)
    first_stop = np.where(stop, days, 21).min(axis=1)
    ambiguous = (first_hit == first_stop) & (first_stop < 21)
    win = first_hit < first_stop
    return (
        win,
        ambiguous,
        np.where(win, 0.07, np.where(first_stop < 21, -0.05, exit_price / entry - 1)),
    )


def run():
    L = pd.read_parquet(D / "ledger.parquet")
    keys = ["date", "symbol"]
    u = L[keys].drop_duplicates()
    p = pd.read_parquet(
        D / "bars.parquet",
        columns=[
            "date",
            "symbol",
            "open",
            "high",
            "low",
            "close",
            "cash_index",
            "breaks",
        ],
    )
    p = p[p.symbol.isin(u.symbol)]
    frame = p.pivot(index="date", columns="symbol")
    i = frame.index.get_indexer(u.date)
    j = frame.close.columns.get_indexer(u.symbol)
    assert (i >= 0).all() and (j >= 0).all()
    t = i[:, None] + np.arange(1, 21)

    def take(k):
        return frame[k].to_numpy(float)[t, j[:, None]]

    h, l, c, o, div, broken = map(
        take, ["high", "low", "close", "open", "cash_index", "breaks"]
    )
    valid = (broken == 0).all(1) & (h[:, 0] > l[:, 0]) & (h[:, -1] > l[:, -1])
    entry = o[:, 0]
    last = c[:, -1] + div[:, -1] - div[:, 0]
    win, amb, pay = outcomes(
        (h >= 1.07 * entry[:, None], l <= 0.95 * entry[:, None]), entry, last
    )
    first_stop = np.where(l <= 0.95 * entry[:, None], np.arange(20), 20).min(axis=1)
    # A gap below a stop fills at the lower open.
    stop_open = o[np.arange(len(o)), np.minimum(first_stop, 19)]
    pay = np.where(
        (~win) & (first_stop < 20), np.minimum(pay, stop_open / entry - 1), pay
    )
    prev = frame.close.to_numpy()[i, j]
    threshold = frame.high.to_numpy()[i, j]
    limit = prev * 0.995

    def measured(x, ok=valid):
        return np.where(ok, x, np.nan)

    u = u.copy()
    u["market"] = measured(last / entry - 1 - 0.006)
    u["limit"] = measured(
        last / np.minimum(entry, limit) - 1 - 0.006, valid & (l[:, 0] < limit)
    )
    u["breakout"] = measured(
        last / np.maximum(entry, threshold) - 1 - 0.006, valid & (h[:, 0] > threshold)
    )
    u["targetFirst"] = measured(win.astype(float))
    u["sameBar"] = measured(amb.astype(float))
    u["stopFirst"] = measured(pay - 0.006)
    u["unambiguous"] = measured(pay - 0.006, valid & ~amb)
    u["shortfall"] = measured((l.min(1) / entry - 1))
    L = L.merge(u, on=keys, validate="many_to_one")
    L["period"] = np.where(L.date < "2026-01-01", "early", "later")
    groups = L.groupby(["period", "strategy", "model"])
    a = groups[list(u.columns[2:])].mean()
    for k in ["market", "limit", "breakout"]:
        a[k + "Fills"] = groups[k].count()
        a[k + "PerSlot"] = (
            L[k].fillna(0).groupby([L.period, L.strategy, L.model]).mean()
        )
    a["slots"] = groups.size()
    a.to_csv(OUT / "execution.csv")


if __name__ == "__main__":
    run()
