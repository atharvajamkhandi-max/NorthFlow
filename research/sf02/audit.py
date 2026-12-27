"""SF02 dated membership and event reconciliation. No changes to source bars."""

import re, json
import pandas as pd
import numpy as np
from .sources import D, OUT, PIT, CACHE, PDF

KEY = ["date", "symbol"]


def holdings():
    tables = []
    for f in sorted((PIT / "output").glob("*.parquet")):
        x = pd.read_parquet(f)
        x = x[x.as_of_date.ge("2024-01-01")].copy()
        x["industry"] = x.industry.str.strip().str.upper().replace("", np.nan)
        x["snapshot"] = pd.to_datetime(x.as_of_date)
        x["available"] = pd.to_datetime(x.pit_available_date).where(
            lambda d: d > x.snapshot + pd.Timedelta(days=15),
            x.snapshot + pd.Timedelta(days=15),
        )
        if f.stem == "pit_nifty_500":
            base = x
        else:
            tables.append(x)
    tests = []
    for k, day in zip(PDF, ["2025-03-31", "2025-08-31", "2026-06-30"]):
        lines = (D / (k + ".txt")).read_text(encoding="utf8").splitlines()
        last = lines.index("Banks", len(lines) - 5) + 1
        groups = base[base.as_of_date == day].groupby("industry").fund_weight_pct.sum()
        for label, pct in zip(lines[last - 10 : last], lines[last - 20 : last - 10]):
            v = groups.get(label.strip().upper(), np.nan)
            tests.append([day, label, float(pct.strip("%")), v])
    a = pd.DataFrame(tests, columns=["month", "industry", "factsheet", "derived"])
    a["difference_pp"] = a.derived - a.factsheet
    a.to_csv(OUT / "fund_checks.csv", index=False)
    keys = ["snapshot", "isin"]
    cross = pd.concat(tables).groupby(keys).industry.agg(["first", "nunique"])
    base = base.drop_duplicates(keys, keep=False).join(cross, on=keys)
    base["conflict"] = base["first"].notna() & (
        (base["first"] != base.industry) | (base["nunique"].gt(1))
    )
    base["confirmed"] = base["first"].eq(base.industry) & ~base.conflict
    base["expiry"] = base.available.map(
        pd.Series(base.available.unique())
        .sort_values()
        .pipe(lambda v: dict(zip(v, v.shift(-1))))
    )
    base["expiry"] = base.expiry.fillna(base.available + pd.Timedelta(days=45))
    base.groupby("snapshot").agg(
        names=("isin", "size"),
        matched=("confirmed", "sum"),
        conflicts=("conflict", "sum"),
        industries=("industry", "nunique"),
    ).to_csv(OUT / "membership.csv")
    base.to_parquet(D / "vintages.parquet")
    return base


def attach(p, h):
    # Use the whole latest release. An absent name is a removal, never carry it forward.
    releases = pd.DatetimeIndex(h.available.unique()).sort_values()
    pos = releases.searchsorted(p.date, side="right") - 1
    p = p.copy()
    p["available"] = pd.Series(releases[pos], index=p.index).where(pos >= 0)
    p = p.merge(
        h[["available", "expiry", "isin", "industry", "confirmed", "conflict"]],
        how="left",
        on=["available", "isin"],
        validate="many_to_one",
    )
    p["industry"] = p.industry.where(
        (p.date < p.expiry)
        & (p.date < p.available + pd.Timedelta(days=45))
        & p.conflict.eq(False)
    )
    return p


def events(exchange):
    t = pd.concat(
        [
            pd.read_parquet(f)
            for f in sorted(D.glob("actions_" + exchange + "*.parquet"))
        ]
    )
    t["date"] = pd.to_datetime(t.ex_date)
    t["issuer"] = t["isin"].str[:6]
    t["factor"] = np.select(
        [t.type.eq("split"), t.type.eq("bonus")],
        [t.face_value_from / t.face_value_to, 1 + t.ratio_num / t.ratio_den],
        1.0,
    )
    t["cash"] = t.cash_amount.where(t.type == "dividend", 0)
    return t[
        t.date.between("2024-03-18", "2026-10-30")
        & t.type.isin(["bonus", "split", "dividend", "demerger", "rights"])
    ].copy()


def reconcile(p, n, b):
    # NSE event ISIN can refer to a different vintage. Cross-check issuer, date, type and terms.
    alias = (
        p[["date", "isin", "symbol"]]
        .drop_duplicates(["date", "isin"], keep=False)
        .rename(columns={"symbol": "historical"})
    )
    n = n.merge(alias, on=["date", "isin"], how="left", validate="many_to_one")
    n["remapped"] = n.historical.notna() & n.symbol.ne(n.historical)
    n["symbol"] = n.historical.fillna(n.symbol)
    b = b.dropna(subset=["issuer"]).copy()
    fields = ["date", "issuer", "type", "factor", "cash"]
    n = n.merge(
        b[fields].drop_duplicates().assign(corroborated=True), on=fields, how="left"
    )
    n["corroborated"] = n.corroborated.eq(True)
    n["uncertain"] = (
        n.type.isin(["rights", "demerger"])
        | ~n.factor.between(0.01, 100)
        | n.cash.isna()
        | n.duplicated(KEY + ["type"], False)
    )
    t = (
        n.groupby(KEY)
        .agg(
            factor=("factor", "prod"),
            cash=("cash", "sum"),
            uncertain=("uncertain", "max"),
            issuer=("issuer", "first"),
            types=("type", lambda v: "+".join(sorted(v))),
            both=("corroborated", "min"),
        )
        .reset_index()
    )
    p = (
        p.merge(t, on=KEY, how="left", validate="one_to_one")
        .sort_values(["symbol", "date"])
        .reset_index(drop=True)
    )
    event = p.types.notna()
    p["factor"] = p.factor.fillna(1.0)
    p["cash"] = p.cash.fillna(0.0)
    prior = p.groupby("symbol").close.shift()
    p["raw"] = p.close / prior - 1
    p["adjusted"] = (p.close * p.factor + p.cash) / prior - 1
    change = p.isin_code.str[:6].ne(p.groupby("symbol").isin_code.shift().str[:6])
    p["breaks"] = (
        change
        | p.uncertain.eq(True)
        | (event & p.issuer.notna() & p.issuer.ne(p.isin_code.str[:6]))
        | (~p.adjusted.between(-0.25, 0.25))
        | ((p.factor != 1) & (p.cash != 0))
    )
    p["ok"] = event & ~p.breaks
    check = n.merge(p[KEY + ["ok", "raw", "adjusted"]], how="left", on=KEY)
    check["matched"] = check.ok.notna()
    check["used"] = check.ok.eq(True)
    check["both_used"] = check.used & check.corroborated
    check.groupby("type").agg(
        events=("symbol", "size"),
        remapped=("remapped", "sum"),
        paired=("corroborated", "sum"),
        matched=("matched", "sum"),
        applied=("used", "sum"),
        paired_applied=("both_used", "sum"),
    ).to_csv(OUT / "actions.csv")
    check.to_parquet(D / "event_review.parquet")
    return p


def main():
    h = holdings()
    p = pd.concat([pd.read_parquet(f) for f in sorted(D.glob("nse_year*.parquet"))])
    p["date"] = pd.to_datetime(p.date)
    p = p[p.date.ge("2024-03-18") & p.series.isin(["EQ", "BE", "BZ"])].drop_duplicates(
        KEY, keep=False
    )
    p = p[
        (p.low > 0)
        & (p.volume > 0)
        & (p.high >= p[["open", "close", "low"]].max(axis=1))
        & (p.low <= p[["open", "close"]].min(axis=1))
    ].copy()
    orig = pd.concat(
        [
            pd.read_parquet(f, columns=KEY + ["close", "volume"])
            for f in sorted(
                OUT.parents[1].joinpath("data/chart_history").glob("*.parquet")
            )
        ]
    ).drop_duplicates(KEY, keep=False)
    p = p.merge(
        orig, how="left", on=KEY, suffixes=("", "_local"), validate="one_to_one"
    )
    p["agree"] = np.isclose(p.close, p.close_local, rtol=0, atol=0.005) & p.volume.eq(
        p.volume_local
    )
    p["isin_code"] = p["isin"]
    p = reconcile(p, events("nse"), events("bse"))
    p = attach(p, h)
    p = p.sort_values(["symbol", "date"])
    # Scale forward only. The ex-date open is already in new-share units.
    p["shares"] = p.factor.where(p.ok, 1.0).groupby(p.symbol).cumprod()
    p["cash"] = p.cash.where(p.ok, 0.0)
    p["cash_index"] = (p.cash * p.shares).groupby(p.symbol).cumsum()
    p["tr_index"] = ((1 + p.adjusted).where(~p.breaks, 1.0)).groupby(p.symbol).cumprod()
    p["turn"] = p.turnover
    p["volume_adj"] = p.volume / p.shares
    for col in ["open", "high", "low", "close"]:
        p[col] *= p.shares
    trades = pd.read_parquet(CACHE / "trades.parquet").drop_duplicates(KEY, keep=False)
    p = p.merge(
        trades[KEY + ["volume", "delivery_percentage"]],
        on=KEY + ["volume"],
        how="left",
        validate="one_to_one",
    )
    p.to_parquet(D / "bars.parquet")
    q = p[p.industry.notna()]
    audit = dict(
        start=str(p.date.min()),
        end=str(p.date.max()),
        sessions=p.date.nunique(),
        bars=len(p),
        local=int(p.close_local.notna().sum()),
        agree=int(p.agree.sum()),
        classified=len(q),
        tickers=q.symbol.nunique(),
        issues=q.isin_code.nunique(),
        industry=q.industry.nunique(),
        paired=int(q.confirmed.sum()),
        delivery=int(q.delivery_percentage.count()),
        jumps=int(p.raw.abs().gt(0.25).sum()),
        resolved=int((p.raw.abs().gt(0.25) & p.ok).sum()),
        quarantined=int((p.adjusted.abs().gt(0.25)).sum()),
    )
    (OUT / "audit.json").write_text(json.dumps(audit, indent=2))
    print(audit)


if __name__ == "__main__":
    main()
