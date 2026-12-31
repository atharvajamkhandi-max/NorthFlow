"""Validate before the legacy NSE parser can coerce dates or discard duplicates."""

import io, re, sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
import numpy as np
import pandas as pd
from providers.nse_provider import NSEProvider
from config.settings import VALID_SERIES, BENCHMARK_INDEX
from scripts.update_overview_indices import parse_report
from analytics.session_caps import parse_caps
from research.nf_q2.pipeline import identities
from .control import sha, read, following


def isin(value):
    if not isinstance(value, str) or not re.fullmatch(
        "[A-Z]{2}[0-9A-Z]{9}[0-9]", value
    ):
        return False
    digits = "".join(str(int(c, 36)) for c in value)
    return (
        sum(
            sum(map(int, str(int(c) * (1 + i % 2))))
            for i, c in enumerate(reversed(digits))
        )
        % 10
        == 0
    )


def listed_issuers(folder, info):
    """Resolve exact issuer records from attested, dated listing files only."""
    from scripts.update_nse_listings import FILES
    if not any(name in info["hashes"] for name in FILES):
        return info
    master = dict(info.get("master", {}))
    ids = dict(info.get("ids", {}))
    seen = set()
    for name in FILES:
        raw = (folder / name).read_bytes()
        if sha(raw) != info["hashes"].get(name):
            raise ValueError("Changed listing file")
        frame = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False,
                            skipinitialspace=True, encoding="latin1")
        frame.columns = frame.columns.str.replace("_", " ", regex=False).str.strip().str.upper()
        if not frame.columns.is_unique:
            raise ValueError("Ambiguous listing headers")
        key = next((k for k in ("ISIN NUMBER","ISIN","ISIN CODE") if k in frame), None)
        if not key:
            raise ValueError("Missing issuer identifiers")
        for row in frame.to_dict("records"):
            symbol = row["SYMBOL"].strip()
            series = row["SERIES"].strip()
            if series not in VALID_SERIES or re.search(r"-RE[0-9]*$", symbol):
                continue
            i = row[key].strip()
            if (not symbol or symbol in seen or not isin(i) or ids.get(symbol, i) != i):
                raise ValueError("Ambiguous issuer in listing file")
            seen.add(symbol)
            listed = row["DATE OF LISTING"].strip()
            fmt = "%d-%b-%y" if name.startswith("SME") else "%d-%b-%Y"
            fields = dict(company=row["NAME OF COMPANY"].strip(), series=series,
                          listed=pd.to_datetime(listed, format=fmt).date().isoformat())
            entry = master.get(symbol, {})
            if not fields["company"] or fields["listed"] > info["day"] or any(
                entry.get(k,v) != v for k,v in fields.items()
            ):
                raise ValueError("Listing conflict")
            master[symbol] = {**entry, **fields}
            ids[symbol] = i
    if not seen or set(master) != set(ids) or len(set(ids.values())) != len(ids):
        raise ValueError("Issuer coverage or uniqueness error")
    return {**info, "master":master, "ids":ids}


def parse_prices(raw, day, last_count, expected_count=None):
    df = pd.read_csv(
        io.BytesIO(raw), dtype=str, keep_default_na=False, skipinitialspace=True
    )
    df.columns = df.columns.str.strip()
    for k in (
        "SYMBOL",
        "SERIES",
        "DATE1",
        "PREV_CLOSE",
        "OPEN_PRICE",
        "HIGH_PRICE",
        "LOW_PRICE",
        "CLOSE_PRICE",
        "TTL_TRD_QNTY",
        "TURNOVER_LACS",
        "DELIV_QTY",
        "DELIV_PER",
    ):
        df[k] = df[k].str.strip()
    if (
        not pd.to_datetime(df.DATE1, format="%d-%b-%Y", errors="coerce")
        .eq(pd.Timestamp(day))
        .all()
    ):
        raise ValueError("Incorrect Bhavcopy date")
    if df.duplicated(["SYMBOL", "SERIES"]).any() or df.SERIES.eq("").any():
        raise ValueError("Duplicate or missing series")
    x = df[df.SERIES.isin(VALID_SERIES)].copy()
    if len(x) < max(2000, 0.95 * last_count) or (expected_count is not None and len(x) != expected_count):
        raise ValueError("Incomplete equity count")
    if (
        x.SYMBOL.duplicated().any()
        or not x.SYMBOL.str.fullmatch(r"[A-Z0-9&.\-]+").all()
    ):
        raise ValueError("Invalid or ambiguous symbol")
    q = NSEProvider()._parse_delivery_bhavcopy(x, day)
    if len(q) != len(x):
        raise ValueError("Invalid closing price")
    q = q.set_index("symbol")
    cols = q[["open", "close", "high", "low", "previous_close", "volume", "turnover"]]
    if (
        not np.isfinite(cols).all().all()
        or (cols.drop(columns="turnover") <= 0).any().any()
        or (q.turnover < 0).any()
        or (q.low > q[["open", "close"]].min(axis=1)).any()
        or (q.high < q[["open", "close"]].max(axis=1)).any()
    ):
        raise ValueError("Invalid OHLC or quantity")
    if (
        (q.volume % 1 != 0)
        | (q.turnover + 501 < q.volume * (q.low - 0.011))
        | (q.turnover - 501 > q.volume * (q.high + 0.011))
    ).any():
        raise ValueError("Inconsistent turnover or volume")
    missing = (
        q.series.isin(["BE", "BZ"])
        & q.delivery_quantity.isna()
        & q.delivery_percentage.isna()
    )
    if not (
        missing
        | (
            q.delivery_quantity.between(0, q.volume)
            & q.delivery_percentage.between(0, 100)
            & (
                (100 * q.delivery_quantity / q.volume - q.delivery_percentage).abs()
                < 0.11
            )
        )
    ).all():
        raise ValueError("Invalid or missing delivery")
    return q.reset_index()


def bhav(raw, day, info, previous):
    if not isinstance(info["rows"], int):
        raise ValueError("Missing verified count")
    q = parse_prices(raw, day, len(previous), info["rows"]).set_index("symbol")
    for symbol, r in q.iterrows():
        identity = info["ids"][symbol]
        if not isin(identity) or info["master"][symbol]["series"] != r.series:
            raise ValueError("Invalid ISIN or series for " + symbol)
        if symbol in previous:
            before, prior_id = previous[symbol]
            if prior_id and prior_id != identity:
                raise ValueError("Changed issuer identity " + symbol)
            if not any(
                e["day"] == day and e["id"] == identity for e in info["actions"]
            ):
                if (
                    abs(r.previous_close / before - 1) > 0.01
                    or max(abs(r.high / before - 1), abs(r.low / before - 1)) > 0.25
                ):
                    raise ValueError("Unexplained price discontinuity " + symbol)
    return q.reset_index()


class VerifiedClose(NSEProvider):
    verified_close = True

    def __init__(self, folder, db, day):
        super().__init__()
        self.day = day
        info = self.info = listed_issuers(folder, read(folder / "evidence.json"))
        if not info.get("source") or info["day"] != day or info["complete"] is not True:
            raise ValueError("Evidence missing")
        with closing(
            sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
        ) as con:
            days = sorted(
                r[0]
                for r in con.execute(
                    "SELECT DISTINCT date FROM daily_prices ORDER BY date DESC LIMIT 23"
                )
            )
            if len(days) != 23 or any(
                following(a) != b for a, b in zip(days, days[1:] + [day])
            ):
                raise ValueError("Missing session in rolling database")
            previous = {
                s: (c, i)
                for s, c, i in con.execute(
                    "SELECT p.symbol,p.close,s.isin FROM daily_prices p LEFT JOIN stocks s USING(symbol) WHERE date=?",
                    (days[-1],),
                )
            }
            old = {
                i: s
                for s, i in con.execute(
                    "SELECT symbol,isin FROM stocks WHERE length(isin)=12 AND active=1"
                )
            }
        identities([{"symbol": s} for s in info["master"]], info, days + [day], False)
        for symbol, m in info["master"].items():
            i = info["ids"][symbol]
            if (
                not isin(i)
                or not m["company"]
                or m["series"] not in VALID_SERIES
                or date.fromisoformat(m["listed"]) > date.fromisoformat(day)
            ):
                raise ValueError("Invalid master record")
            if (
                i in old
                and old[i] != symbol
                and not any(
                    e["id"] == i and e["kind"] == "rename" and e["day"] == day
                    for e in info["actions"]
                )
            ):
                raise ValueError("Unverified symbol change")

        def checked(k):
            blob = (folder / (k + ".csv")).read_bytes()
            if sha(blob) != info["hashes"][k]:
                raise ValueError("Source hash changed")
            return blob

        self.prices = bhav(checked("bhav"), day, info, previous)
        d = date.fromisoformat(day)
        raw = checked("indices").decode("utf-8-sig")
        self.indices = parse_report(d, raw)
        idx = pd.read_csv(io.StringIO(raw))
        idx = idx[
            (idx["Index Name"].str.strip().str.upper() == BENCHMARK_INDEX)
            & (idx["Index Date"].str.strip() == d.strftime("%d-%m-%Y"))
        ]
        if len(idx) != 1:
            raise ValueError("Benchmark missing")
        o, h, l, c = [
            float(idx[k + " Index Value"].iloc[0])
            for k in ("Open", "High", "Low", "Closing")
        ]
        if not 0 < l <= min(o, c) <= max(o, c) <= h or not np.isfinite(h):
            raise ValueError("Benchmark OHLC invalid")
        self.index = pd.DataFrame(
            [dict(date=day, index_name=BENCHMARK_INDEX, open=o, close=c, high=h, low=l)]
        )
        self.caps = checked("caps")
        if len(parse_caps(io.BytesIO(self.caps), pd.Timestamp(day))) < 2000:
            raise ValueError("Cap coverage insufficient")

    def get_trading_days(self, start, end):
        return [self.day] if str(start) <= self.day <= str(end) else []

    def get_daily_equity_data(self, trade_date):
        if trade_date != self.day:
            raise ValueError("Outside verified close")
        return self.prices.copy()

    def get_index_data(self, index_name, from_date, to_date):
        if to_date != self.day or index_name != BENCHMARK_INDEX:
            raise ValueError("Benchmark mismatch")
        return self.index.copy()

    def update_master(self, db, data):
        info = self.info
        listings = []
        with closing(sqlite3.connect(db)) as con, con:
            for s, row in info["master"].items():
                i = info["ids"][s]
                con.execute(
                    "UPDATE stocks SET active=0 WHERE isin=? AND symbol<>?", (i, s)
                )
                prev = con.execute(
                    "SELECT isin FROM stocks WHERE symbol=?", (s,)
                ).fetchone()
                if prev and prev[0] and prev[0] != i:
                    raise ValueError("Symbol reuse requires review")
                con.execute(
                    """INSERT INTO stocks(symbol,company_name,isin,series,active) VALUES(?,?,?,?,1)
                ON CONFLICT(symbol) DO UPDATE SET company_name=excluded.company_name,isin=excluded.isin,series=excluded.series""",
                    (s, row["company"], i, row["series"]),
                )
                listings.append(
                    (
                        s,
                        row["company"],
                        row["listed"],
                        row["series"] in ("SM", "ST", "SZ"),
                    )
                )
                classification = row.get("classification")
                if classification:
                    a = classification
                    if (
                        not a["reference"]
                        or not a["sector"]
                        or not a["industry"]
                        or date.fromisoformat(a["effective"])
                        > date.fromisoformat(self.day)
                    ):
                        raise ValueError("Undated classification")
                    con.execute(
                        "UPDATE stocks SET macro_sector=?,industry=?,basic_industry=? WHERE symbol=?",
                        (a["sector"], a["industry"], a["basic"], s),
                    )
                    n = con.execute(
                        "UPDATE stock_classification_master_v3 SET company_name=?,isin=?,sector=?,industry=?,classification_source=?,effective_from=?,last_verified=? WHERE symbol=?",
                        (
                            row["company"],
                            i,
                            a["sector"],
                            a["industry"],
                            a["reference"],
                            a["effective"],
                            self.day,
                            s,
                        ),
                    ).rowcount
                    if n > 1:
                        raise ValueError("Ambiguous classification")
                    if not n:
                        con.execute(
                            "INSERT INTO stock_classification_master_v3(symbol,company_name,isin,sector,industry,classification_source,effective_from,last_verified) VALUES(?,?,?,?,?,?,?,?)",
                            (
                                s,
                                row["company"],
                                i,
                                a["sector"],
                                a["industry"],
                                a["reference"],
                                a["effective"],
                                self.day,
                            ),
                        )
        pd.DataFrame(listings, columns=["symbol", "company", "listed", "sme"]).to_csv(
            data / "nse_listings.csv", index=False
        )
        path = data / "overview_indices.csv"
        history = pd.read_csv(path)
        if history.date.max() >= self.day:
            raise ValueError("Unexpected index revision")
        pd.concat(
            [
                history,
                pd.DataFrame(self.indices, columns=["date", "index_name", "close"]),
            ]
        ).to_csv(path, index=False)
        (data / date.fromisoformat(self.day).strftime("mcap%d%m%Y.csv")).write_bytes(
            self.caps
        )
