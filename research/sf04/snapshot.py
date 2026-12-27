"""Bounded historical preview. Never package as-of outcomes for the selected date."""

from .learn import retrieve
from .library import *


def matches(x, fields, stock):
    key = "symbol" if stock else "sector"
    test = x[x.date == END]
    train = x[(x.pos < test.pos.min() - 22) & x["net20"].notna()]
    refs, ds = retrieve(train, test, fields, 20)
    rows = {}
    for r, (_, q) in enumerate(test.iterrows()):
        aa = train.iloc[refs[r][refs[r] >= 0]]
        rows[q[key]] = [
            dict(
                id=v.id,
                symbol=v[key],
                date=str(v.date.date()),
                family=v.family,
                distance=ds[r, j],
                pre=v.pre,
                after=v.after,
            )
            for j, (_, v) in enumerate(aa.iterrows())
        ]
    return rows


def run():
    d = pd.read_parquet(W / "stocks.parquet")
    g = pd.read_parquet(W / "sectors.parquet")
    b = pd.read_parquet(OLD / "bars.parquet")
    # Only materialize paths for selected neighbours. Adjusted closes normalized to signal.
    stockclose = b.close.loc[:END]
    ret = (
        pd.read_parquet(OLD / "dated.parquet")
        .pivot(index="date", columns="sector", values="dayret")
        .reindex(b.index)
        .loc[:END]
    )
    sectorclose = (1 + ret.fillna(0)).cumprod().where(ret.notna())

    def paths(frame, stock):
        key = "symbol" if stock else "sector"
        close = stockclose if stock else sectorclose
        j = close.columns.get_indexer(frame[key])
        i = frame.pos.values
        assert min(j) >= 0
        # Historical close paths use complete windows only and exclude known breaks.
        eligible = (i + 20 < len(close)) & (i >= 20)
        ok = close.notna()
        if stock:
            ok = ok & b.breaks.loc[:END].eq(False)
        complete = (
            ok.rolling(41)
            .sum()
            .eq(41)
            .to_numpy()[np.minimum(i + 20, len(close) - 1), j]
        )
        frame = frame[(eligible & complete) | (frame.date == END)].copy()
        frame["pre"] = frame.pos
        frame["after"] = frame.pos
        if not stock:
            frame["net20"] = 1.0
        result = matches(frame, S1 if stock else G1, stock)
        for cases in result.values():
            for v in cases:
                t = int(v["pre"])
                a = close[v["symbol"]].values
                assert t + 20 < len(close)
                v["pre"] = (a[t - 20 : t + 1] / a[t] - 1).round(4).tolist()
                v["after"] = (a[t + 1 : t + 21] / a[t] - 1).round(4).tolist()
        return result

    sm = paths(d, True)
    gm = paths(g, False)
    sectors = []
    stocks = []
    for key, a in g.groupby("sector"):
        s = a.sort_values("date").tail(30)
        v = s.iloc[-1]
        assert v.date == END
        series = sectorclose[key].values
        sectors.append(
            dict(
                name=key,
                kind="sector",
                family=v.family,
                pre=(series[-21:] / series[-1] - 1).round(4).tolist(),
                cases=gm[key],
                history=s[
                    [
                        "momentum",
                        "emerging",
                        "acceleration",
                        "breadth",
                        "share",
                        "m20",
                        "durable",
                    ]
                ].values.tolist(),
                dates=s.date.dt.strftime("%Y-%m-%d").tolist(),
                rel=v.m20 - g[g.date == END].m20.mean(),
            )
        )
        now = d[(d.date == END) & (d.sector == key)].copy()
        for label, mask, metric in [
            ("Leader", now.leader, "rs3"),
            ("Emerging", now.emergent, "deltaRS"),
            ("Active shadow", now.shadow & now.activated, "spa"),
            ("Base 2", now.continuation, "impulse"),
            ("Recovery", now.reversal, "higherLow"),
        ]:
            if not mask.any():
                continue
            v = now[mask].sort_values(metric, ascending=False).iloc[0]
            s = v.symbol
            bars = pd.concat(
                [b[k][s].loc[:END].tail(100) for k in ["open", "high", "low", "close"]],
                axis=1,
            )
            bars.columns = ["o", "h", "l", "c"]
            vol = d[d.symbol == s].set_index("date").volume
            bars["v"] = vol.reindex(bars.index)
            # Retain only contiguous observed bars, do not invent volume.
            missing = bars.isna().any(axis=1) | b.breaks[s].reindex(bars.index).ne(
                False
            )
            if missing.any():
                bars = bars[bars.index > missing[missing].index.max()]
            if len(bars) < 21 or s in {t["name"] for t in stocks}:
                continue
            stocks.append(
                dict(
                    name=s,
                    kind="stock",
                    family=v.family,
                    group=label,
                    metric=metric,
                    value=v[metric],
                    sector=key,
                    industry=v.industry,
                    rs=v.rs3,
                    volume=v.vol,
                    turn=v.turn,
                    volatility=v.volatility,
                    delivery=v.delivery_percentage,
                    pre=(bars.c.tail(21) / bars.c.iloc[-1] - 1).round(4).tolist(),
                    cases=sm[s],
                    bars=[[str(i.date()), *r.tolist()] for i, r in bars.iterrows()],
                    signals=d[(d.symbol == s) & (d.date <= END)]
                    .tail(10)
                    .family.tolist(),
                )
            )
    # Full as-of index is local only. UI ships one example per group, up to 24 neighbours.
    (W / "retrieval.json").write_text(
        json.dumps([sm, gm], default=float, allow_nan=False)
    )
    m = pd.read_csv(ROOT / "models.csv")
    reliability = pd.read_csv(ROOT / "reliability.csv")
    payload = dict(
        day=str(END.date()),
        sectors=sectors,
        stocks=stocks,
        models=m.to_dict("records"),
        reliability=reliability.to_dict("records"),
    )

    def clean(x):
        if isinstance(x, dict):
            return {k: clean(v) for k, v in x.items()}
        if isinstance(x, list):
            return [clean(v) for v in x]
        if isinstance(x, (float, np.floating)):
            return round(float(x), 5) if np.isfinite(x) else None
        return x

    (ROOT / "terminal.json").write_text(
        json.dumps(
            clean(payload), default=float, allow_nan=False, separators=(",", ":")
        ),
        encoding="utf8",
    )
    print(
        "Radar sectors, preview examples, indexed stocks",
        len(sectors),
        len(stocks),
        len(sm),
    )
