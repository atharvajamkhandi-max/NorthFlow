"""Read-only consumption of the existing verified nf2-data export.

No exchange credentials, alternate price database or recommendations in this mode.
Only the two immutable revisions selected by control.py are checked out.
"""
import json
import re
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

from research.nf_quant.daily import validate, read_day, generate
from .control import following, read, sha, write


def inspect_close(market, db, day):
    validate(market, day)
    if db.is_symlink() or not db.is_file():
        raise ValueError("Unsafe database path")
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as con:
        con.execute("PRAGMA trusted_schema=OFF")
        if con.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Source database damaged")
        if not con.execute("""SELECT 1 FROM pipeline_logs WHERE trade_date=?
            AND stage='DAILY_PIPELINE_COMPLETE' AND status='SUCCESS'""", (day,)).fetchone():
            raise ValueError("No successful ingestion for this close")
        q, days, bars = read_day(market, con)
        if any(following(a) != b for a, b in zip(days, days[1:])):
            raise ValueError("Gap in source calendar")
        price = con.execute("""SELECT symbol, open, high, low, close, volume, turnover,
            previous_close, delivery_quantity, delivery_percentage, series
            FROM daily_prices WHERE date=?""", (day,)).fetchall()
    rows = {r["symbol"]:r for r in market["rows"] if r["close"] is not None}
    if set(rows) != {p[0] for p in price} or len(price) != len(rows):
        raise ValueError("Quote coverage differs from source")
    import math
    from config.settings import VALID_SERIES
    for sym, o,h,l,c,v,t,prev,qty,pct,series in price:
        r = rows[sym]
        if not (series in VALID_SERIES and 0 < l <= min(o,c) <= max(o,c) <= h
                and all(math.isfinite(x) for x in (o,h,l,c,v,t,prev))
                and prev > 0 and v > 0 and v == int(v) and t >= 0
                and v*(l-0.011)-501 <= t <= v*(h+0.011)+501
                and v == r["volume"] and abs(t/1e7-r["traded_cr"]) < 0.000001):
            raise ValueError("Invalid market observation " + sym)
        if qty is None and pct is None and series in ("BE","BZ") and r["delivery"] is None:
            continue
        if not (qty is not None and pct is not None and 0 <= qty <= v
                and 0 <= pct <= 100 and abs(qty*100/v-pct) < 0.11
                and r["delivery"] == pct):
            raise ValueError("Delivery mismatch " + sym)
    # Keep the actual selection functions. Discard names and do not pass any
    # prior signals. With no verified identity history, novelty is unknowable.
    batch = generate(day, q, [], bars)
    return dict(priced=len(price), total=len(q), eligible=batch["eligible"],
                candidates=batch["candidates"], breadth=batch["breadth"],
                sectors={name:{k:v for k,v in row.items() if k != "leader"}
                         for name,row in batch["sectors"].items()})


def watchlist(rows, dest):
    assets = Path("dashboard/assets")
    page = (assets/"watchlists.html").read_text(encoding="utf8")
    store = "\n".join((assets/f).read_text(encoding="utf8") for f in ["company_mark.js","watch_store.js"])
    quotes = {r["symbol"]:dict(company_name=r["company_name"],close=r["close"],
        return_1d=r["change"],delivery_percentage=r["delivery"],volume_ratio=r["volume_ratio"]) for r in rows}
    text = json.dumps(quotes, allow_nan=False).replace("<", r"\u003c")
    dest.write_text(page.replace("/*STORE*/",store).replace("/*QUOTES*/",text)
        .replace("/*MODE*/",'"dark"'),encoding="utf8")


def prepare(src, db, dest, state):
    day = state["session"]
    def file(name):
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+",name):
            raise ValueError("Unexpected asset name")
        path = src/name
        if path.is_symlink() or not path.is_file() or path.stat().st_size >= 25*1024**2:
            raise ValueError("Missing or unsafe snapshot asset " + name)
        return path

    if file("source").read_text().strip() != state["sourceCommit"]:
        raise ValueError("Source revision changed")
    status = read(file("status.json"))
    m = read(file("market.json"))
    if status["day"] != day or status["schema"] != 10 or any(m[k] != status[k] for k in ("day","stocks","charts","caps","schema")):
        raise ValueError("Incompatible snapshot")
    stats = inspect_close(m, db, day)
    # Never import executable HTML, JS, remote paths, or previous signals.
    dest.mkdir(parents=True, exist_ok=False)
    for name in ["archive.json","status.json","filter_replay.csv","market.pdf","mood.json",
                 "predictions.bin","matured.bin","signals.bin",
                 *[f"matches{k}.json" for k in (1,3,5,10,20)],
                 *[f"candles-{k}.bin" for k in range(4)]]:
        shutil.copyfile(file(name),dest/name)
    for k in {int(r["entity_key"])//128 for r in read(dest/"archive.json")["entities"]}:
        name = f"ledger-{k}.bin"
        shutil.copyfile(file(name),dest/name)
    for row in m["rows"]:
        for key in ("final_action","buy_zone_min","buy_zone_max","stop_loss_price","target_1_price","target_2_price"):
            row.pop(key,None)
        if row["file"]:
            match = re.fullmatch(r"(\d+)-"+day, row["file"])
            if not match:
                raise ValueError("Unexpected chart name")
            shutil.copyfile(file(match[1]+".json"),dest/(row["file"]+".json"))
    research = read(file("research.json"))
    for group in research.get("groups",[]):
        group["final_action"] = "Descriptive only"
    write(dest/"research.json",research)
    watchlist(m["rows"],dest/"lists.html")
    m.update(tomorrow=None, tracking={}, coverage="analysis")
    write(dest/"market.json",m)
    return dict(day=day, model="NF-Q2", mode="analysis", created=state["preparedAt"],
                analysis=stats, snapshot=state["snapshot"], replay=False,
                history=[], picks=[], monitoring={}, health={}, sectors=stats["sectors"])


def receipt(src, db, state, payload):
    return dict(day=state["session"], mode="analysis", snapshot=state["snapshot"],
                sourceCommit=state["sourceCommit"], preparedAt=state["preparedAt"],
                database=sha(db.read_bytes()), market=sha((src/"market.json").read_bytes()),
                view=sha(payload), recommendations="withheld")
