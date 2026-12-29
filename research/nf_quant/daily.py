"""NF-Q1. Private, local post-snapshot job. No network calls or model fitting."""

import argparse
from collections import Counter
from datetime import datetime, timezone, timedelta, date
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
import numpy as np
import pandas as pd
from .engine import choose

VERSION = "NF-Q1"
HERE = Path(__file__).parent
ROOT = HERE.parents[1]
IST = timezone(timedelta(hours=5, minutes=30))
DATA = ROOT / "northflow2/public/data"
DB = ROOT / "data/market_flow.db"
MODELS = {"continuation": "baseline", "discovery": "freshMom"}


def encode(data):
    return json.dumps(
        data, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode()


def atomic(path, raw, immutable=False):
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.exists() and path.read_bytes() == raw:
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as t:
        t.write(raw)
        t.flush()
        os.fsync(t.fileno())
    try:
        if immutable:
            os.link(t.name, path)
        else:
            os.replace(t.name, path)
    finally:
        Path(t.name).unlink(missing_ok=True)


def validate(m, asof):
    rows = m["rows"]
    if m["day"] != asof or len(rows) != m["stocks"] or len(rows) < 2000:
        raise ValueError("Stale or incomplete session")
    if len({r["symbol"] for r in rows}) != len(rows) or sum(
        bool(r.get("file")) for r in rows
    ) < 0.95 * len(rows):
        raise ValueError("Incomplete chart coverage or duplicate symbols")


def read_day(m, db):
    # One daily read. The stock desk already computes EMA, RSI and setup labels.
    q = pd.DataFrame(m["rows"]).set_index("symbol")
    ds = pd.read_sql_query(
        "select date,symbol,series,close,high,low,volume,turnover,previous_close from daily_prices order by date",
        db,
    )
    if ds.date.max() != m["day"] or ds.duplicated(["date", "symbol"]).any():
        raise ValueError("Price calendar mismatch")
    days = sorted(ds.date.unique())[-24:]
    if len(days) != 24 or np.diff(
        pd.to_datetime(days).values.astype("datetime64[D]")
    ).max() > np.timedelta64(6, "D"):
        raise ValueError("Calendar interrupted")
    ds = ds[ds.date.isin(days)]
    if ds.groupby("date").size().min() < 0.8 * len(q):
        raise ValueError("Insufficient daily coverage")
    now = ds[ds.date.eq(m["day"])].set_index("symbol")
    matched = q.close.dropna()
    if len(matched) < 0.9 * len(q) or not np.allclose(
        now.close.reindex(matched.index), matched, atol=0.006, rtol=0
    ):
        raise ValueError("Snapshot and exchange prices disagree")

    def mat(k):
        return (
            ds.pivot(index="symbol", columns="date", values=k)
            .reindex(q.index)
            .to_numpy(float)
        )

    c, h, l, v, t, prev = map(
        mat, ["close", "high", "low", "volume", "turnover", "previous_close"]
    )
    valid = (c > 0) & (l > 0) & (h >= c) & (l <= c) & (v > 0) & (t > 0)
    valid &= np.isfinite(c + h + l + v + t)
    with np.errstate(divide="ignore", invalid="ignore"):
        discontinuity = (
            (np.abs(c[:, 1:] / c[:, :-1] - 1) > 0.25)
            | (np.abs(prev[:, 1:] / c[:, :-1] - 1) > 0.01)
            | ~(prev[:, 1:] > 0)
        )
        q["impulse"] = c[:, -4] / c[:, -24] - 1
        q["pullback"] = c[:, -1] / h[:, -23:].max(1) - 1
        q["momentum"] = c[:, -1] / c[:, -16] - 1
        q["volumeX"] = v[:, -1] / v[:, -21:-1].mean(1)
        q["above"] = c[:, -1] > c[:, -20:].mean(1)
        q["priorAbove"] = c[:, -4] > c[:, -23:-3].mean(1)
        q["trend"] = c[:, -1] / c[:, -21] - 1
        q["priorTrend"] = c[:, -4] / c[:, -24] - 1
    q["classification"] = q.macro_sector.fillna("").str.strip()
    q["status"] = np.select(
        [
            q.close.isna(),
            q.classification.str.upper().eq("EXCHANGE TRADED FUNDS"),
            now.series.reindex(q.index).ne("EQ"),
            ~valid.all(1),
            discontinuity.any(1),
            q.close.lt(10) | (t[:, -20:].mean(1) < 1e7),
            q.classification.str.upper().isin(["", "UNCLASSIFIED"]),
        ],
        [
            "No current quote",
            "Fund",
            "Other series",
            "Short or incomplete history",
            "Continuity check",
            "Liquidity or price",
            "Sector missing",
        ],
        default="Eligible",
    )
    # The first outcome observation comes strictly after the recorded close.
    bars = {
        s: [float(r.high), float(r.low), float(r.close), float(r.previous_close)]
        for s, r in now.iterrows()
        if r.volume > 0
        and np.isfinite(r.high + r.low + r.close + r.previous_close)
        and 0 < r.low <= r.close <= r.high
    }
    return q, days, bars


def board(x):
    a = x.groupby("classification").agg(
        n=("close", "size"),
        breadth=("above", "mean"),
        old=("priorAbove", "mean"),
        move=("trend", "mean"),
        prior=("priorTrend", "mean"),
    )
    a = a[a.n >= 5].copy()
    if len(a) < 4:
        raise ValueError("Insufficient classified groups")
    a["rank"] = a.move.rank(method="min", ascending=False).astype(int)
    a["was"] = a.prior.rank(method="min", ascending=False).astype(int)
    cutoff = max(1, int(np.ceil((len(a) - 1) * 0.25)))
    a["phase"] = np.select(
        [
            (a["rank"] <= cutoff) & (a.was > cutoff),
            a["rank"] <= cutoff,
            a.was <= cutoff,
            (a["rank"] < a.was) & (a.breadth > a.old),
            a["rank"] > a.was,
        ],
        ["New leader", "Leading", "Lost leadership", "Emerging", "Weakening"],
        default="Stable",
    )
    a["change"] = a.breadth - a.old
    a["leader"] = x.groupby("classification").momentum.idxmax()
    return a.sort_values("rank").round(5).to_dict("index")


def updates(prior, bars):
    out = []
    for age, batch in enumerate(reversed(prior[-20:]), 1):
        for r in batch["picks"]:
            key = r["key"]
            p = prior[-1]["active"].get(
                key, {"high": None, "low": None, "last": r["price"], "touch": None}
            )
            if age > 1 and key not in prior[-1]["active"]:
                raise ValueError("Broken checkpoint")
            b = bars.get(r["symbol"])
            if (
                p.get("broken")
                or not b
                or abs(b[3] / p["last"] - 1) > 0.01
                or abs(b[2] / p["last"] - 1) > 0.25
            ):
                out.append((key, dict(broken=True, age=age)))
                continue
            high, low, end = [
                round(100 * (value / r["price"] - 1), 5) for value in b[:3]
            ]
            out.append(
                (
                    key,
                    dict(
                        high=max(high, p["high"] if age > 1 else high),
                        low=min(low, p["low"] if age > 1 else low),
                        last=b[2],
                        end=end,
                        age=age,
                        touch=p["touch"]
                        or (age if b[0] >= r["price"] * 1.07 - 1e-9 else None),
                    ),
                )
            )
    return dict(out)


def generate(day, q, prior, bars, outcome_fn=updates):
    x = q[q.status.eq("Eligible")].copy()
    sectors = board(x)
    y = x[(x.impulse >= 0.05) & x.pullback.between(-0.15, 0)].copy()
    y["symbolKey"] = y.index
    y = y.sort_values(["momentum", "symbolKey"], ascending=[False, True])
    y["sectorRank"] = y.groupby("classification").cumcount() + 1
    y["rank"] = range(1, len(y) + 1)
    picks = []
    seq = prior[-1]["seq"] + 1 if prior else 0
    for model in MODELS:
        last = {
            r["symbol"]: r
            for b in prior[-20:]
            for r in b["picks"]
            if r["model"] == model
        }
        previous = {s: r["seq"] for s, r in last.items()}
        names = choose(y.index.tolist(), previous, seq, model == "discovery")
        for i, s in enumerate(names):
            v = y.loc[s]
            prev = last.get(s)
            # Nonoverlapping evidence buckets are distinct from rolling queue memory.
            window = prev.get("window", prev["seq"]) if prev else seq
            if seq - window >= 20:
                window = seq
            state = "First discovery"
            if prev:
                state = (
                    "Strengthening"
                    if v.momentum > prev["momentum"]
                    else "Weakening" if v.momentum < prev["momentum"] else "Confirmed"
                )
            picks.append(
                dict(
                    key=f"{VERSION}/{day}/{model}/{s}",
                    seq=seq,
                    symbol=s,
                    rank=i + 1,
                    model=model,
                    first=prev["first"] if prev else day,
                    day=day,
                    previous=prev["day"] if prev else None,
                    age=seq - prev["initial"] if prev else 0,
                    initial=prev["initial"] if prev else seq,
                    window=window,
                    mentions=prev["mentions"] + 1 if prev else 1,
                    state=state,
                    price=v.close,
                    start=prev["start"] if prev else v.close,
                    sector=v.classification,
                    momentum=v.momentum,
                    impulse=v.impulse,
                    pullback=v.pullback,
                    volume=v.volumeX,
                    momentumRank=int(v["rank"]),
                    sectorRank=int(v.sectorRank),
                )
            )
    return dict(
        seq=seq,
        day=day,
        model=VERSION,
        total=len(q),
        eligible=len(x),
        candidates=len(y),
        breadth=float(x.above.mean()),
        median=float(x.momentum.median()),
        reasons=dict(Counter(q.status)),
        sectors=sectors,
        picks=picks,
        active=outcome_fn(prior, bars),
    )


def public(batch, prior):
    history = []
    settled = []
    for age, b in enumerate(reversed(prior[-60:]), 1):
        for r in b["picks"]:
            result = (batch if age <= 20 else prior[-age + 20])["active"][r["key"]]
            history.append(dict(**r, outcome=result))
            if age >= 20:
                settled.append((r, result))
    monitoring = {}
    for model in MODELS:
        matured = [(r, z) for r, z in settled if r["model"] == model]
        valid = [(r, z) for r, z in matured if not z.get("broken")]
        pct = lambda a: round(100 * sum(a) / len(a), 2) if a else None
        monitoring[model] = dict(
            n=len(valid),
            missing=len(matured) - len(valid),
            hit7=pct([z["high"] >= 7 for r, z in valid]),
            median=float(np.median([z["high"] for r, z in valid])) if valid else None,
            byRank=[
                pct([z["high"] >= 7 for r, z in valid if r["rank"] == i])
                for i in range(1, 6)
            ],
            unique=len({r["symbol"] for r, z in valid}),
        )
    previous = prior[-20:]
    drift = (
        {
            k: batch[k] - float(np.mean([b[k] for b in previous]))
            for k in ["breadth", "median", "candidates"]
        }
        if previous
        else None
    )
    out = {k: v for k, v in batch.items() if k != "active"}
    out.update(history=history, monitoring=monitoring, drift=drift)
    return out


def run(state, data=DATA, db_path=DB, asof=None, stage=None):
    start = time.perf_counter()
    now = datetime.now(IST)
    raw = (data / "market.json").read_bytes()
    m = json.loads(raw)
    day = m["day"]
    if asof is None and now.hour < 16:
        raise ValueError("Waiting for completed NSE session")
    validate(m, asof or now.date().isoformat())
    signature = sha256(raw + db_path.read_bytes()).hexdigest()
    folder = state / VERSION
    logs = sorted(folder.glob("????-??-??.json"))
    dest = folder / (day + ".json")
    if logs and logs[-1] > dest:
        raise ValueError("Cannot move the publication clock backward")
    prior = [json.loads(f.read_bytes()) for f in logs[-61:] if f != dest][-60:]
    if any(
        x["model"] != VERSION or x["seq"] != y["seq"] - 1
        for x, y in zip(prior, prior[1:])
    ):
        raise ValueError("Invalid state chain")
    if dest.exists():
        b = json.loads(dest.read_bytes())
        if b["signature"] != signature:
            raise ValueError("Conflicting inputs for a sealed session")
        action = "restored"
    else:
        from contextlib import closing

        with closing(
            sqlite3.connect(
                db_path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True
            )
        ) as db:
            q, days, bars = read_day(m, db)
        if prior and (
            prior[-1]["day"] != days[-2] or len(q) < prior[-1]["total"] * 0.95
        ):
            raise ValueError("Missing session or coverage drop")
        b = generate(day, q, prior, bars)
        b.update(
            created=now.isoformat(timespec="seconds"),
            signature=signature,
            source="Private replay" if asof else "Experimental close",
        )
        action = "computed"
    payload = encode(public(b, prior))
    if (data / "market.json").read_bytes() != raw:
        raise ValueError("Changed snapshot during calculation")
    for r in b["picks"]:
        s = next(v for v in m["rows"] if v["symbol"] == r["symbol"])
        for path in {data, stage or data}:
            bars = json.loads((path / (s["file"] + ".json")).read_bytes())
            if (
                not bars
                or bars[-1][0] != b["day"]
                or abs(bars[-1][4] - r["price"]) > 0.006
            ):
                raise ValueError("Missing or mismatched chart")
    if not dest.exists():
        atomic(dest, encode(b), True)
    atomic(data / "opportunities.json", payload)
    print(
        action,
        day,
        b["reasons"],
        b["candidates"],
        len(b["picks"]),
        len(payload),
        round(time.perf_counter() - start, 3),
    )
    return b


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--as-of")
    args = parser.parse_args()
    for attempt in range(3):
        try:
            run(args.state, asof=args.as_of)
            break
        except (sqlite3.OperationalError, OSError):
            if attempt == 2:
                raise
            time.sleep(2**attempt)
