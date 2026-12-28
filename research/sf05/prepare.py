"""Annual streaming input normalization and observable-only features."""

from .sources import *
from research.sf02.features import MAP
from research.sf02.audit import attach
import numpy as np
import gc

LEGACY = {
    "Health": "PHARMACEUTICALS",
    "Technology": "SOFTWARE",
    "Transport": "TRANSPORTATION",
    "Transport equipment": "AUTO|AUTO ANCILLARIES",
    "Industrials": "INDUSTRIAL CAPITAL GOODS|ENGINEERING SERVICES",
    "Consumer staples": "CONSUMER NON DURABLES",
    "Materials": "CEMENT|MINERALS/MINING|PAPER|PAPER, FOREST & JUTE PRODUCTS",
    "Chemicals": "PESTICIDES|FERTILISERS|CHEMICALS",
    "Construction": "CONSTRUCTION PROJECT",
    "Consumer discretionary": "TEXTILE PRODUCTS|TEXTILES - SYNTHETIC|TEXTILES - COTTON|MEDIA & ENTERTAINMENT|HOTELS, RESORTS AND OTHER RECREATIONAL ACTIVITIES|HOTELS/ RESORTS AND OTHER RECREATIONAL ACTIVITIES",
}
CROSS = {**{s: k for k, v in LEGACY.items() for s in v.split("|")}, **MAP}
KEY = ["date", "symbol"]


def save(name, x):
    x.to_csv(ROOT / (name + ".csv"), index=False, float_format="%.8g")


def history():
    frames = []
    for f in (PIT / "output").glob("*.parquet"):
        x = pd.read_parquet(f)
        x = x[x.as_of_date.between("2019-09-01", "2023-12-31")].copy()
        x["industry"] = x.industry.str.strip().str.upper()
        x["available"] = pd.concat(
            [
                pd.to_datetime(x.pit_available_date),
                pd.to_datetime(x.as_of_date) + pd.Timedelta(days=15),
            ],
            axis=1,
        ).max(axis=1)
        if f.stem == "pit_nifty_500":
            base = x
        else:
            frames.append(x)
    keys = ["available", "isin"]
    base = base.drop_duplicates(keys, keep=False).join(
        pd.concat(frames).groupby(keys).industry.agg(["first", "nunique"]), on=keys
    )
    base["conflict"] = base["first"].notna() & (
        (base["first"] != base.industry) | (base["nunique"] > 1)
    )
    base["confirmed"] = base["first"].eq(base.industry) & ~base.conflict
    base["expiry"] = base.available + pd.Timedelta(days=45)
    return pd.concat([base, pd.read_parquet(D / "vintages.parquet")], ignore_index=True)


def year(y, hist, tail):
    p = pd.read_parquet(
        source(y, False)[0],
        columns="date symbol series isin open high low close volume turnover".split(),
    )
    p["date"] = pd.to_datetime(p.date)
    p = p[p.series.isin(["EQ", "BE", "BZ"])].drop_duplicates(KEY, keep=False)
    p = p[
        (p.low > 0)
        & (p.volume > 0)
        & (p.high >= p[["open", "close", "low"]].max(axis=1))
        & (p.low <= p[["open", "close"]].min(axis=1))
    ].copy()
    a = pd.read_parquet(source(y, True)[0])
    a["date"] = pd.to_datetime(a.ex_date)
    a = a[a.type.isin(["bonus", "split", "dividend", "rights", "demerger"])].copy()
    alias = (
        p.dropna(subset=["isin"])
        .drop_duplicates(["date", "isin"], keep=False)
        .set_index(["date", "isin"])
        .symbol
    )
    a["symbol"] = (
        alias.reindex(pd.MultiIndex.from_frame(a[["date", "isin"]]))
        .fillna(
            pd.Series(
                a.symbol.values, index=pd.MultiIndex.from_frame(a[["date", "isin"]])
            )
        )
        .values
    )
    a["factor"] = np.select(
        [a.type == "split", a.type == "bonus"],
        [a.face_value_from / a.face_value_to, 1 + a.ratio_num / a.ratio_den],
        1.0,
    )
    a["cash"] = a.cash_amount.where(a.type.eq("dividend"), 0)
    a["bad"] = (
        a.type.isin(["rights", "demerger"])
        | ~a.factor.between(0.01, 100)
        | a.cash.isna()
        | a.duplicated(KEY + ["type"], False)
    )
    a["issuer"] = a["isin"].str[:6]
    a = a.groupby(KEY).agg(
        factor=("factor", "prod"),
        cash=("cash", "sum"),
        bad=("bad", "max"),
        issuer=("issuer", "first"),
    )
    p = p.join(a, on=KEY).sort_values(["symbol", "date"])
    p["event"] = p.factor.notna()
    p["factor"] = p.factor.fillna(1.0)
    p["cash"] = p.cash.fillna(0.0)
    prev = p.groupby("symbol").close.shift()
    firm = p["isin"].str[:6]
    prevfirm = firm.groupby(p.symbol).shift()
    first = prev.isna()
    if tail is not None:
        prev = prev.fillna(p.symbol.map(tail.close))
        prevfirm = prevfirm.where(~first, p.symbol.map(tail["isin"].str[:6]))
    p["r"] = (p.close * p.factor + p.cash) / prev - 1
    p["breaks"] = (
        p.bad.eq(True)
        | ~p.r.between(-0.25, 0.25)
        | (p.factor.ne(1) & p.cash.ne(0))
        | (firm.notna() & prevfirm.notna() & firm.ne(prevfirm))
        | (firm.notna() & p.issuer.notna() & firm.ne(p.issuer))
        | (firm.isna() & p.factor.ne(1))
    )
    p["delivery"] = np.nan
    if y >= 2024:
        old = pd.read_parquet(
            D / "bars.parquet",
            columns=KEY
            + ["adjusted", "breaks", "delivery_percentage", "cash", "factor", "types"],
            filters=[
                ("date", ">=", pd.Timestamp(y, 1, 1)),
                ("date", "<", pd.Timestamp(y + 1, 1, 1)),
            ],
        ).set_index(KEY)
        idx = pd.MultiIndex.from_frame(p[KEY])
        z = old.reindex(idx)
        mask = p.date.ge("2024-03-18")
        assert z.breaks.notna().values[mask].all()
        for k, v in [
            ("delivery", "delivery_percentage"),
            ("r", "adjusted"),
            ("breaks", "breaks"),
            ("factor", "factor"),
            ("cash", "cash"),
        ]:
            p.loc[mask, k] = z[v].values[mask].astype(p[k].dtype)
        p.loc[mask, "event"] = z.types.notna().values[mask]
    p["cash"] = p.cash.where(~p.breaks, 0.0)
    p["factor"] = p.factor.where(~p.breaks, 1.0)
    p["sector"] = None
    if y >= 2019:
        p = attach(p, hist)
        p["sector"] = p.industry.map(CROSS)
    p["eq"] = p.series.eq("EQ")
    p["identified"] = p["isin"].notna()
    t = p.groupby("symbol")[["close", "isin"]].last()
    p = p[
        KEY
        + " eq identified open high low close volume turnover factor cash r breaks delivery sector event".split()
    ].sort_values(KEY)
    return p, t


def matrix(p):
    # Preserve caller order for the positional gather back to the input rows.
    dates = pd.DatetimeIndex(p.date.unique()).sort_values()
    names = pd.Index(p.symbol.unique()).sort_values()
    i = dates.get_indexer(p.date)
    j = names.get_indexer(p.symbol)

    def w(k):
        m = np.full((len(dates), len(names)), np.nan)
        m[i, j] = p[k].to_numpy(dtype=float)
        return pd.DataFrame(m, index=dates, columns=names)

    return dates, names, i, j, w


def features(p, y):
    dates, names, i, j, w = matrix(p)
    factor = w("factor").fillna(1.0).cumprod()
    close = w("close") * factor
    vol = w("volume") / factor
    hi = w("high") * factor
    lo = w("low") * factor
    liquid = w("turnover").rolling(20).mean()
    valid = (
        w("breaks").rolling(60).sum().eq(0)
        & liquid.ge(1e7)
        & w("close").ge(10)
        & w("eq").eq(1)
    )
    take = valid.values[i, j] & (dates.year[i] == y)
    u = p.loc[take, KEY + ["sector", "delivery", "r"]].copy()
    x = i[take]
    z = j[take]

    def add(k, val):
        u[k] = val.to_numpy()[x, z].astype("float32")

    add("liquid", np.log(liquid.where(liquid > 0)))
    add("impulse", close.shift(3) / close.shift(23) - 1)
    add("pullback", close / hi.rolling(23).max() - 1)
    add("mom", close / close.shift(20) - 1)
    add("rs", close / close.shift(3) - 1)
    add("momentum", close / close.shift(15) - 1)
    add("volume", vol / vol.shift().rolling(20).mean())
    add("eff", close.diff(10).abs() / close.diff().abs().rolling(10).sum())
    add("sigma", w("r").rolling(20).std())
    add("speed", np.log(close).diff(5) / 5 - np.log(close).diff(20) / 20)
    add("tight", (hi.rolling(3).max() - lo.rolling(3).min()) / close)
    add("higher", lo.rolling(3).min() / lo.shift(3).rolling(5).min() - 1)
    add("fast", close > close.rolling(20).mean())
    add("turn", w("turnover"))
    u["continuation"] = (u.impulse >= 0.05) & u.pullback.between(-0.15, 0)
    return u


def run(sample=False):
    start = time.monotonic()
    hist = history()
    tail = prev = None
    seen = set()
    logs = []
    for y in ([2023] if sample else range(2010, 2027)):
        if time.monotonic() - start > budget["max_seconds_per_stage"]:
            raise TimeoutError()
        f = W / f"raw{y}.parquet"
        u = W / f"obs{y}.parquet"
        if not sample and f.exists() and u.exists():
            p = pd.read_parquet(f)
            tail = pd.read_parquet(W / f"tail{y}.parquet")
        else:
            p, tail = year(y, hist, tail)
            if sample:
                p = p[p.symbol.isin(p.symbol.unique()[:100])]
            a = features(
                pd.concat([prev, p], ignore_index=True) if prev is not None else p, y
            )
            assert not a.duplicated(KEY).any()
            if sample:
                assert len(a) > 100 and a.date.min() > p.date.min()
                print(len(p), len(a), a.sector.notna().sum())
                return
            tail.to_parquet(W / f"tail{y}.parquet")
            p.to_parquet(f, index=False)
            a.to_parquet(u, index=False)
            del a
        prev = p[p.date.isin(p.date.unique()[-65:])].copy()
        seen.update(p.symbol.unique())
        print(
            y,
            p.date.nunique(),
            len(seen),
            round(time.monotonic() - start, 1),
            flush=True,
        )
        del p
        gc.collect()


if __name__ == "__main__":
    run("--sample" in sys.argv)
