"""Provisional stock-only extension to the site's last stored close, never in replay."""

import sqlite3
from .walk import *
from .prepare import features
from .publish import analogues


def run():
    assert (
        digest(W / "nse08112026.csv")
        == "0957123246e06fec4fa4d361c515cbda4bb707a66d7548cced610e8a2e2b4bf8".lower()
    )
    # Immutable snapshot in the pinned worktree. Refuse uncheckpointed SQLite data.
    wal = Path("data/market_flow.db-wal")
    assert not wal.exists() or wal.stat().st_size == 0
    with sqlite3.connect(
        "file:data/market_flow.db?mode=ro&immutable=1", uri=True
    ) as con:
        q = pd.read_sql_query(
            "select date,symbol,previous_close,series,turnover,delivery_percentage as delivery,close as dbclose,volume as dbvol from daily_prices",
            con,
            parse_dates=["date"],
        )
    chart = pd.read_parquet("data/chart_history/2026.parquet")
    chart["date"] = pd.to_datetime(chart.date)
    extra = pd.read_csv(W / "nse08112026.csv", skipinitialspace=True)
    assert extra.DATE1.eq("08-Nov-2026").all()
    extra = extra[extra.SERIES.isin(["EQ", "BE", "BZ"])].drop_duplicates(
        "SYMBOL", keep=False
    )
    extra = extra.rename(
        columns=dict(
            SYMBOL="symbol",
            OPEN_PRICE="open",
            LOW_PRICE="low",
            HIGH_PRICE="high",
            CLOSE_PRICE="close",
            TTL_TRD_QNTY="volume",
        )
    )
    extra["date"] = pd.Timestamp("2026-11-08")
    assert not chart.date.eq(extra.date.iloc[0]).any()
    chart = pd.concat(
        [chart, extra[KEY + ["open", "high", "low", "close", "volume"]]],
        ignore_index=True,
    )
    q = pd.concat(
        [
            q,
            extra.assign(
                series=extra.SERIES,
                previous_close=extra.PREV_CLOSE,
                dbclose=extra.close,
                dbvol=extra.volume,
                turnover=extra.TURNOVER_LACS * 1e5,
                delivery=pd.to_numeric(extra.DELIV_PER, errors="coerce"),
            )[q.columns],
        ],
        ignore_index=True,
    )
    last = chart.date.max()
    assert last == q.date.max() == pd.Timestamp("2026-12-24")
    days = sorted(chart.date.unique())[-62:]
    chart = (
        chart[chart.date.isin(days)]
        .drop_duplicates(KEY, keep=False)
        .sort_values(["symbol", "date"])
    )
    p = chart.merge(q, on=KEY, how="left", validate="one_to_one")
    prev = p.groupby("symbol").close.shift()
    p["r"] = p.close / prev - 1
    p["breaks"] = (
        (~p.r.between(-0.25, 0.25))
        | (p.volume <= 0)
        | (p.low <= 0)
        | (p.high < p.close)
        | (p.low > p.close)
    )
    recent = p.date >= q.date.min()
    agreement = (abs(p.close - p.dbclose) < 0.005) & (p.dbvol == p.volume)
    p["breaks"] |= recent & (
        ~agreement | (abs(prev - p.previous_close) > 0.01) | p.previous_close.isna()
    )
    p["sector"] = None
    p["eq"] = p.series == "EQ"
    p["factor"] = 1.0
    d = features(p, last.year)
    d = d[d.date == last].copy()
    d["market"] = d.mom.mean()
    d["participation"] = d.fast.mean()
    d["interaction"] = d.eff * d.impulse
    print(
        last, agreement[p.date == last].sum(), len(d), d.continuation.sum(), flush=True
    )
    d = d[d.continuation].copy()
    x, fields = data("broad")
    y = labels(x, "broad", ["net20", "hit20", "fail20"])
    a = x[y.net20.notna()].copy()
    a["y"] = y.net20
    if (W / "refit_broad.npz").exists():
        f = np.load(W / "refit_broad.npz")
        m = [f[k] for k in ["mean", "sd", "prior", "weights"]]
    else:
        v = valid_labels(y[y.net20.notna()], 20, False)
        del x, y
        # Fit on all matured archival cases with no hypothetical labels after October.
        M = 0
        for i in range(0, len(a), 40000):
            M = M + moments(a.iloc[i : i + 40000][fields].values, v[i : i + 40000])
        m = fit(M, len(fields))
        np.savez(
            W / "refit_broad.npz",
            fields=fields,
            mean=m[0],
            sd=m[1],
            prior=m[2],
            weights=m[3],
        )
    pred, c = forecast(m, d[fields].values)
    d["estimate"] = pred[:, 0]
    d["positive"] = [fields[j] for j in c.argmax(1)]
    d["negative"] = [fields[j] for j in c.argmin(1)]
    d = d.nlargest(10, "estimate").copy()
    examples = analogues(a.tail(20000), d, fields, 20)
    d["winsOf8"] = [sum(r[2] > 0 for r in g) for g in examples]
    d["support"] = [
        next((r[0] + " " + str(r[1].date()) for r in g if r[2] > 0), None)
        for g in examples
    ]
    d["failure"] = [
        next((r[0] + " " + str(r[1].date()) for r in g if r[2] <= 0), None)
        for g in examples
    ]
    save(
        "recent_stock_only",
        d[
            KEY
            + [
                "estimate",
                "positive",
                "negative",
                "impulse",
                "pullback",
                "volume",
                "delivery",
                "winsOf8",
                "support",
                "failure",
            ]
        ],
    )


if __name__ == "__main__":
    run()
