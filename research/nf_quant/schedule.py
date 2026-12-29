"""Private post-export runner. Run once per existing snapshot or poll after close."""

import argparse
import json
import logging
from pathlib import Path
import sqlite3
import time
from datetime import datetime
from .daily import IST, DATA, DB, VERSION, atomic, encode, run, validate


def tick(state, target, asof=None, data=DATA, db_path=DB):
    # Only publish to a local staging site whose data was already validated
    # and exported by the North Flow snapshot workflow.
    if target and (
        not (target / "index.html").is_file()
        or not list((target / "assets").glob("Quant-*.js"))
    ):
        raise ValueError("Missing private quant build")
    source = (data / "market.json").read_bytes()
    m = json.loads(source)
    validate(m, asof or datetime.now(IST).date().isoformat())
    dest = target / "data" if target else data
    if (dest / "market.json").read_bytes() != source:
        raise ValueError("Wait for the complete matching site export")
    if (state / "paused").exists():
        return False
    # A file change while awaiting an export must not advance the release marker.
    b = run(state, data, db_path, asof, stage=dest)
    raw = (data / "opportunities.json").read_bytes()
    payload = json.loads(raw)
    if (
        payload["signature"] != b["signature"]
        or payload["day"] != m["day"]
        or (dest / "market.json").read_bytes() != source
    ):
        raise ValueError("Concurrent publication, retry")
    atomic(state / "published" / VERSION / (b["day"] + ".json"), raw, True)
    atomic(dest / "opportunities.json", raw)
    atomic(
        state / "latest.json",
        encode(dict(day=b["day"], signature=b["signature"], model=VERSION)),
    )
    return True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--state", type=Path, required=True)
    p.add_argument(
        "--web",
        type=Path,
        help="Optional matching static preview, otherwise use the private Vite export",
    )
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--as-of")
    mode.add_argument("--watch", action="store_true")
    a = p.parse_args()
    done = None
    while True:
        now = datetime.now(IST)
        # Watch the existing end-of-day export during NSE publication hours.
        if not a.watch or (now.weekday() < 5 and now.hour >= 16):
            for attempt in range(3):
                try:
                    files = [DATA / "market.json", DB]
                    if a.web:
                        files.extend([a.web / "data/market.json", a.web / "index.html"])
                    stamp = tuple(f.stat().st_mtime_ns for f in files)
                    if done != stamp and tick(a.state, a.web, a.as_of):
                        done = stamp
                    break
                except (OSError, ValueError, sqlite3.OperationalError) as err:
                    logging.warning("Last valid intelligence retained. %s", err)
                    if attempt == 2:
                        if not a.watch:
                            raise
                    else:
                        time.sleep(2**attempt)
        if not a.watch:
            break
        time.sleep(300)


if __name__ == "__main__":
    main()
