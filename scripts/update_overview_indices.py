"""Archive official NSE price-index closes for the market overview."""
import csv
import io
import sqlite3
import math
from datetime import date
from pathlib import Path


import requests

DATA = Path(__file__).resolve().parents[1] / "data"
NAMES = {"NIFTY 50", "NIFTY 500", "NIFTY MIDCAP 100", "NIFTY MIDCAP 150"}


def fetch(session):
    day = date.fromisoformat(session)
    for host in ("nsearchives.nseindia.com", "archives.nseindia.com"):
        try:
            url = f"https://{host}/content/indices/ind_close_all_{day:%d%m%Y}.csv"
            response = requests.get(url, timeout=15, headers={
                "User-Agent": "Mozilla/5.0", "Referer": "https://www.nseindia.com/"})
            response.raise_for_status()
            return parse_report(day, response.text)
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            print(f"{host} {session}: {exc}")
    raise ValueError(f"No complete index report for {session}")


def parse_report(day, text):
    session = day.isoformat()
    rows = []
    for row in csv.DictReader(io.StringIO(text.lstrip("\ufeff"))):
        name = row["Index Name"].strip().upper()
        if name in NAMES | {"NIFTY BANK", "INDIA VIX"} and row["Index Date"].strip() == day.strftime("%d-%m-%Y"):
            close = float(row["Closing Index Value"])
            if math.isfinite(close) and close > 0:
                rows.append((session, name, close))
    if len(rows) != 6 or {row[1] for row in rows} != NAMES | {"NIFTY BANK", "INDIA VIX"}:
        raise ValueError(f"Incomplete index report for {session}")
    return rows


if __name__ == "__main__":
    path = DATA / "overview_indices.csv"
    history = {}
    if path.exists():
        with path.open(encoding="utf-8-sig") as source:
            for row in csv.DictReader(source):
                history.setdefault(row["date"], set()).add(row["index_name"])
    with sqlite3.connect(DATA / "market_flow.db") as db:
        sessions = db.execute("SELECT DISTINCT date FROM daily_prices ORDER BY date DESC LIMIT 100").fetchall()
    for day, in sessions:
        known = history.get(day, set())
        if (NAMES | {"NIFTY BANK", "INDIA VIX"}) <= known:
            continue
        try:
            rows = fetch(day)
        except ValueError as exc:
            print(f"::warning::{exc}")
            continue
        new = not path.exists()
        with path.open("a", newline="", encoding="utf-8") as out:
            writer = csv.writer(out, quoting=csv.QUOTE_ALL, lineterminator="\n")
            if new:
                writer.writerow(["date", "index_name", "close"])
            writer.writerows(row for row in rows if row[1] not in known)
