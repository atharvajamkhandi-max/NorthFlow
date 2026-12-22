"""Keep the verified exchange file available when live downloads are unavailable."""
import sqlite3
from io import BytesIO
from zipfile import ZipFile, BadZipFile

import pandas as pd
import requests

from analytics.session_caps import parse_caps
from config.settings import DATA_DIR


def archive():
    with sqlite3.connect((DATA_DIR / "market_flow.db").as_uri()+"?mode=ro",uri=True) as db:
        day = pd.Timestamp(db.execute("select max(date) from daily_prices").fetchone()[0])
    path = DATA_DIR / f"mcap{day:%d%m%Y}.csv"
    if path.exists():
        return
    for host in ("nsearchives.nseindia.com","archives.nseindia.com"):
        try:
            r=requests.get(f"https://{host}/archives/equities/bhavcopy/pr/PR{day:%d%m%y}.zip",
                           headers={"User-Agent":"Mozilla/5.0","Referer":"https://www.nseindia.com/"},timeout=12)
            r.raise_for_status()
            with ZipFile(BytesIO(r.content)) as z:
                raw=z.read(next(n for n in z.namelist() if n.lower().endswith(path.name)))
            values=parse_caps(BytesIO(raw),day)
            if len(values)<2000:
                continue
            path.write_bytes(raw)
            print(path.name,len(values))
            return
        except (requests.RequestException,BadZipFile,StopIteration,KeyError,ValueError):
            continue
    print(f"::warning::No verified cap file for {day.date()}. Retry on next ingestion.")


if __name__=="__main__":
    archive()
