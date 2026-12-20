"""Archive official NSE price-index closes for the market overview."""
import csv
import io
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import pandas as pd
import requests

DATA = Path(__file__).resolve().parents[1] / "data"
NAMES = {"NIFTY 50", "NIFTY 500", "NIFTY MIDCAP 100", "NIFTY MIDCAP 150"}


def fetch(session):
    day = date.fromisoformat(session)
    url = f"https://nsearchives.nseindia.com/content/indices/ind_close_all_{day:%d%m%Y}.csv"
    response = requests.get(url, timeout=25)
    response.raise_for_status()
    rows = []
    for row in csv.DictReader(io.StringIO(response.text.lstrip("\ufeff"))):
        name = row["Index Name"].strip().upper()
        if name in NAMES | {"NIFTY BANK", "INDIA VIX"} and row["Index Date"].strip() == day.strftime("%d-%m-%Y"):
            close = float(row["Closing Index Value"])
            if close > 0:
                rows.append((session, name, close))
    if not NAMES.issubset({row[1] for row in rows}):
        raise ValueError(f"Incomplete index report for {session}")
    return rows


if __name__ == "__main__":
    path = DATA / "overview_indices.csv"
    columns = ["date", "index_name", "close"]
    history = pd.read_csv(path) if path.exists() else pd.DataFrame(columns=columns)
    with sqlite3.connect(DATA / "market_flow.db") as db:
        sessions = db.execute("SELECT DISTINCT date FROM market_benchmark ORDER BY date DESC LIMIT 100").fetchall()
    missing = [day for day, in sessions if day not in set(history.date)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for day, rows in zip(missing, pool.map(fetch, missing)):
            history = pd.concat([history, pd.DataFrame(rows, columns=columns)], ignore_index=True)
    history.sort_values(columns[:2]).to_csv(path, index=False)
