"""Small date gate for the existing public workflow. No second ingester."""
import csv
import os
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path
from .control import expected, following, now, read


def target(root, at, manual="", force=False):
    cutoff = expected(at)
    if manual:
        if date.fromisoformat(manual).isoformat() != manual or manual > cutoff:
            raise ValueError("Invalid session")
        return manual
    db = root/"market_flow.db"
    with closing(sqlite3.connect(db.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)) as c:
        latest = c.execute("select max(date) from daily_prices").fetchone()[0]
        if not latest or latest > cutoff:
            raise ValueError("Check DB and exchange calendar")
        if not c.execute("""SELECT 1 FROM pipeline_logs WHERE trade_date=? AND
              stage='DAILY_PIPELINE_COMPLETE' AND status='SUCCESS'""",(latest,)).fetchone():
            raise ValueError("Partial database. Restore verified checkpoint before advancing")
    if latest < cutoff:
        # Exactly one new date per upstream export. Never jump a missing day.
        return following(latest)
    with (root/"overview_indices.csv").open(encoding="utf-8-sig") as fp:
        indices = {r["index_name"] for r in csv.DictReader(fp) if r["date"] == latest}
    complete = (len(indices) >= 6 and read(root/"watch_history/live.json").get("day")==latest
        and read(root/"behaviour.json").get("day")==latest
        and (root/date.fromisoformat(latest).strftime("mcap%d%m%Y.csv")).is_file())
    return latest if force or not complete else ""


if __name__ == "__main__":
    day = target(Path("data"),now(),os.getenv("MANUAL_DATE",""),os.getenv("MANUAL_FORCE")=="true")
    print("Processing",day or "no new session")
    with open(os.environ["GITHUB_OUTPUT"],"a") as f:
        print("day="+day,file=f)
