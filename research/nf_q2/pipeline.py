"""Private close adapter. Use only completed, immutable export bundles."""

import argparse, json, os, re, sqlite3, tempfile, time
from contextlib import closing, contextmanager
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from collections import Counter
from statistics import mean
from research.nf_quant.daily import (
    atomic,
    encode,
    generate,
    public,
    validate,
    read_day,
    IST,
)

VERSION = "NF-Q2"
CLOSED = {
    2026: "0115 0126 0303 0326 0331 0403 0414 0501 0528 0626 0914 1002 1020 1110 1124 1225",
    2027: "0126 0310 0322 0326 0414 0415 0419 0517 0616",
}
SPECIAL = {"2026-02-01", "2026-11-08", "2027-10-29"}


def trading(d):
    if d.year not in CLOSED:
        raise ValueError("Calendar needs review")
    return str(d) in SPECIAL or (
        d.weekday() < 5 and d.strftime("%m%d") not in CLOSED[d.year].split()
    )


def completed(now):
    now = now.astimezone(IST)
    d = now.date()
    if now.hour < (22 if str(d) in SPECIAL else 16):
        d -= timedelta(days=1)
    while not trading(d):
        d -= timedelta(days=1)
    return str(d)


def following(day):
    d = date.fromisoformat(day) + timedelta(days=1)
    while not trading(d):
        d += timedelta(days=1)
    return str(d)


def digest(raw):
    return sha256(raw).hexdigest()


def load_inputs(data, db_path, day, replay):
    if str(date.fromisoformat(day)) != day or not trading(date.fromisoformat(day)):
        raise ValueError("Invalid session")
    raw = (data / "market.json").read_bytes()
    m = json.loads(raw)
    validate(m, day)
    info = {} if replay else json.loads((data / "integrity.json").read_bytes())
    signature = digest(
        encode([digest(raw), digest(db_path.read_bytes()), info, replay])
    )
    if not replay and (
        info.get("day") != day
        or info.get("complete") is not True
        or not info.get("source")
        or info.get("marketSHA") != digest(raw)
        or info.get("dbSHA") != digest(db_path.read_bytes())
    ):
        raise ValueError("Unverified delivery")
    if not replay:
        observed = datetime.fromisoformat(info["observedAt"])
        if (
            observed.tzinfo is None
            or str(observed.astimezone(IST).date()) != day
            or observed.astimezone(IST).strftime("%H%M")
            < ("1200" if day in SPECIAL else "1530")
            or observed > datetime.now(IST)
        ):
            raise ValueError("Invalid close timestamp")
    return m, info, signature


def identities(rows, info, days, replay):
    if replay:
        return {
            r["symbol"]: "preview:" + r["symbol"] + ":" + str(r.get("listed"))
            for r in rows
        }, {}
    ids = {r["symbol"]: info["ids"][r["symbol"]] for r in rows}
    if len(set(ids.values())) != len(ids) or any(
        not re.fullmatch("[A-Z]{2}[A-Z0-9]{9}[0-9]", i) for i in ids.values()
    ):
        raise ValueError("Ambiguous security")
    if str(date.fromisoformat(info["from"])) != info["from"] or info["from"] > days[0]:
        raise ValueError("Action window incomplete")
    events = {}
    for e in info["actions"]:
        if (
            str(date.fromisoformat(e["day"])) != e["day"]
            or e["day"] > days[-1]
            or not e["reference"]
        ):
            raise ValueError("Invalid action provenance")
        if e["day"] < days[0]:
            continue
        if e["kind"] in ("split", "bonus") and not 0 < float(e["factor"]) < 10000:
            raise ValueError("Invalid price basis")
        key = (e["day"], e["id"])
        if key in events:
            raise ValueError("Resolve compound event")
        events[key] = e
    return ids, events


def marks(prior, bars, by_id, events, day):
    out = {}
    for age, b in enumerate(reversed(prior[-20:]), 1):
        for r in b["picks"]:
            key = r["key"]
            p = (
                prior[-1]["active"][key]
                if age > 1
                else dict(last=r["price"], factor=1.0)
            )
            s = by_id.get(r["id"])
            bar = bars.get(s)
            e = events.get((day, r["id"]), {})
            kind = e.get("kind")
            reason = p.get("reason")
            if not reason and kind not in (
                None,
                "split",
                "bonus",
                "rename",
                "dividend",
            ):
                reason = kind or "Unknown event"
            if not reason and not bar:
                reason = "Coverage or identity gap"
            if not reason:
                scale = float(e["factor"]) if kind in ("split", "bonus") else 1.0
                basis = p["last"] / scale
                if (
                    min(abs(bar[3] / basis - 1), abs(bar[3] / p["last"] - 1)) > 0.01
                    or max(abs(v / basis - 1) for v in bar[:3]) > 0.25
                ):
                    reason = "Price discontinuity"
            if reason:
                out[key] = dict(age=age, broken=True, reason=reason)
                continue
            factor = p["factor"] * scale
            peak = max(bar[0] * factor, p.get("peak", 0))
            trough = min(bar[1] * factor, p.get("trough", float("inf")))
            move = lambda price: 100 * (price / r["price"] - 1)
            out[key] = dict(
                age=age,
                factor=factor,
                peak=peak,
                trough=trough,
                high=move(peak),
                low=move(trough),
                end=move(bar[2] * factor),
                last=bar[2],
                symbol=s,
                touch=p.get("touch") or (age if move(peak) >= 7 - 1e-9 else None),
            )
    return out


def compute(m, info, signature, prior, db_path, replay):
    day = m["day"]
    with closing(
        sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as db:
        if replay:
            db.execute(
                f"CREATE TEMP VIEW daily_prices AS SELECT * FROM main.daily_prices WHERE date <= '{day}'"
            )
        q, days, bars = read_day(m, db)
    if any(following(a) != b for a, b in zip(days, days[1:])):
        raise ValueError("Missed exchange session")
    if prior and (
        prior[-1]["day"] != days[-2]
        or len(q) < 0.95 * prior[-1]["total"]
        or prior[-1]["replay"] != replay
    ):
        raise ValueError("Archive gap, coverage or provenance change")
    ids, events = identities(m["rows"], info, days, replay)
    by_id = {i: s for s, i in ids.items()}
    for (_, i), e in events.items():
        if i in by_id and e["kind"] not in ("rename", "dividend"):
            q.at[by_id[i], "status"] = "Action in history"
    memory = [
        dict(
            b,
            picks=[
                dict(r, symbol=by_id[r["id"]]) for r in b["picks"] if r["id"] in by_id
            ],
        )
        for b in prior[-20:]
    ]
    b = generate(
        day,
        q,
        memory,
        bars,
        outcome_fn=lambda *_: marks(prior, bars, by_id, events, day),
    )
    b.update(
        model=VERSION,
        engine="NF-Q1",
        signalClose=info.get("observedAt"),
        signature=signature,
        replay=replay,
        created=datetime.now(IST).isoformat(timespec="seconds"),
        source=(
            "Private replay · provisional identities and actions"
            if replay
            else "Verified export · price only"
        ),
        ipoCount=sum(bool(r.get("ipo")) for r in m["rows"]),
    )
    for r in b["picks"]:
        r.update(
            id=ids[r["symbol"]],
            quality="Provisional" if replay else "Verified input",
            setup=str(q.at[r["symbol"], "pattern"] or ""),
        )
        r["key"] = r["key"].replace("NF-Q1/", VERSION + "/")
        a = b["sectors"].get(r["sector"], {})
        r["support"] = ["Positive prior impulse", "Ranked 15-session momentum"]
        if r["volume"] >= 1:
            r["support"].append("Above average volume")
        if a.get("breadth", 0) > 0.5:
            r["support"].append("Broad participation")
        r["cautions"] = [
            label
            for check, label in [
                (r["volume"] < 1, "Below average volume"),
                (r["pullback"] < -0.05, "Deep pullback"),
                (r["momentum"] <= 0, "Nonpositive momentum"),
                (a.get("breadth", 1) < 0.5, "Narrow sector breadth"),
                (not a, "Limited sector sample"),
            ]
            if check
        ]
    b["evidence"] = dict(source=info.get("source"), actions=list(events.values()))
    return b, {
        r["id"]: bars.get(by_id.get(r["id"]), [None] * 3)[2]
        for x in prior
        for r in x["picks"]
    }


def present(b, prior, latest):
    out = public(b, prior)
    out["picks"] = [r.copy() for r in b["picks"]]
    out.pop("evidence")
    out.pop("signature")
    for r in out["history"] + out["picks"]:
        r["current"] = latest.get(r["id"]) if "outcome" in r else r["price"]
        r.pop("id")
    for model, stat in out["monitoring"].items():
        rows = [
            r
            for r in out["history"]
            if r["model"] == model
            and r["outcome"]["age"] == 20
            and not r["outcome"].get("broken")
        ]
        highs = [r["outcome"]["high"] for r in rows]
        stat.update(
            avg=mean(highs) if highs else None,
            hits=[
                (
                    round(100 * sum(v >= t for v in highs) / len(highs), 2)
                    if highs
                    else None
                )
                for t in (5, 7, 10, 15, 20)
            ],
            windows=len({(r["symbol"], r["window"]) for r in rows}),
        )
    p = b["picks"]
    out["health"] = dict(
        distinct=len({r["id"] for r in p}),
        repeats=sum(r["mentions"] > 1 for r in p),
        slots=len(p),
        sectors=dict(Counter(r["sector"] for r in p)),
        memory=min(20, len(prior)),
    )
    return encode(out)


@contextmanager
def exclusive(root):
    root.mkdir(parents=True, exist_ok=True)
    with closing(
        sqlite3.connect(root.parent / (root.name + ".lock"), timeout=0)
    ) as lock:
        lock.execute("BEGIN IMMEDIATE")
        yield


def archive(root):
    files = sorted(root.glob("????-??-??"))
    prior = []
    last = None
    for j, path in enumerate(files):
        meta = json.loads((path / "seal.json").read_bytes())
        if (
            meta["parent"] != last
            or meta["day"] != path.name
            or (j and following(files[j - 1].name) != path.name)
        ):
            raise ValueError("Broken archive chain")
        last = digest(encode(meta))
        if j < len(files) - 61:
            continue
        raw = (path / "signals.json").read_bytes()
        values = (path / "outcomes.json").read_bytes()
        if digest(raw) != meta["signals"] or digest(values) != meta["outcomes"]:
            raise ValueError("Corrupt archive")
        b = json.loads(raw)
        if b["day"] != path.name or b["seq"] != j or b["model"] != VERSION:
            raise ValueError("Invalid sequence")
        b["active"] = json.loads(values)
        prior.append(b)
    return prior, last


def seal(root, b, parent, payload):
    raw = encode({k: v for k, v in b.items() if k != "active"})
    values = encode(b["active"])
    with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
        t = Path(tmp) / "new"
        atomic(t / "signals.json", raw)
        atomic(t / "outcomes.json", values)
        atomic(
            t / "seal.json",
            encode(
                dict(
                    day=b["day"],
                    signals=digest(raw),
                    outcomes=digest(values),
                    parent=parent,
                )
            ),
        )
        atomic(t / "q2.json", payload)
        t.rename(root / b["day"])


def process(root, data, db, day, replay=False):
    with exclusive(root):
        prior, parent = archive(root)
        m, info, sig = load_inputs(data, db, day, replay)
        if prior and prior[-1]["day"] == day:
            if sig != prior[-1]["signature"]:
                raise ValueError("Conflict with sealed session")
            b = prior.pop()
            payload = (root / day / "q2.json").read_bytes()
            if digest(payload) != b["viewSHA"]:
                raise ValueError("Corrupt view")
            return payload
        prior = prior[-60:]
        b, latest = compute(m, info, sig, prior, db, replay)
        for r in b["picks"]:
            row = next(x for x in m["rows"] if x["symbol"] == r["symbol"])
            if not re.fullmatch(r"[\w-]+", row["file"] or ""):
                raise ValueError("Invalid chart")
            bars = json.loads((data / (row["file"] + ".json")).read_bytes())
            if not bars or bars[-1][0] != day or abs(bars[-1][4] - r["price"]) > 0.006:
                raise ValueError("Chart mismatch")
        payload = present(json.loads(encode(b)), prior, latest)
        b["viewSHA"] = digest(payload)
        if load_inputs(data, db, day, replay)[2] != sig:
            raise ValueError("Inputs changed")
        seal(root, b, parent, payload)
        return payload
