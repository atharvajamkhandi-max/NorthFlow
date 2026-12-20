"""Publish one full-universe scan alongside its exact end-of-day inputs."""
from hashlib import sha256
from pathlib import Path

import pandas as pd
from config.settings import DATABASE_PATH, DATA_DIR

OUTPUT = DATA_DIR / "quality_scan.parquet"


def fingerprint():
    here = Path(__file__).resolve().parent
    digest = sha256()
    for path in [here / "picks_tracker_service.py", here / "setup_groups.py",
                 here / "scan_cache.py", here.parents[1] / "analytics/setup_patterns.py",
                 DATA_DIR / "verified_listing_dates.csv"]:
        if path.exists():
            digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    for path in [DATABASE_PATH, *sorted((DATA_DIR / "chart_history").glob("*.parquet"))]:
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
    return digest.hexdigest()


def read_scan(day):
    if not OUTPUT.exists():
        return None
    try:
        rows = pd.read_parquet(OUTPUT)
        if rows.empty or rows["_day"].iat[0] != day or rows["_source"].iat[0] != fingerprint():
            return None
        return rows.drop(columns=["_day", "_source"])
    except (OSError, ValueError, KeyError):
        return None


def publish(rows, day):
    temp = OUTPUT.with_suffix(".tmp")
    rows.assign(_day=day, _source=fingerprint()).to_parquet(temp, index=False)
    temp.replace(OUTPUT)


if __name__ == "__main__":
    from dashboard.components.picks_tracker_service import calculate_scan
    from database.db import Database

    with Database().get_connection() as conn:
        day = conn.execute("SELECT MAX(date) FROM daily_prices").fetchone()[0]
    publish(calculate_scan(day), day)
