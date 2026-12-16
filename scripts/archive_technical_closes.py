"""Keep daily closes for technical studies before the rolling OHLCV database is trimmed."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile

import pandas as pd


def merge_archive(archive, recent):
    if recent.empty:
        return
    previous = pd.read_parquet(archive) if archive.exists() else recent.iloc[:0]
    combined = pd.concat([previous, recent]).drop_duplicates(["symbol", "date"], keep="last")
    combined = combined.sort_values(["symbol", "date"]).reset_index(drop=True)
    if combined.equals(previous.reset_index(drop=True)):
        return
    with NamedTemporaryFile(dir=archive.parent, suffix=".parquet", delete=False) as temp:
        path = Path(temp.name)
    try:
        combined.to_parquet(path, index=False, compression="zstd", row_group_size=4096)
        path.replace(archive)
    finally:
        path.unlink(missing_ok=True)


def update_archive(data):
    with closing(sqlite3.connect((data / "market_flow.db").as_uri() + "?mode=ro", uri=True)) as conn:
        recent = pd.read_sql_query("SELECT date, symbol, open, high, low, close, volume FROM daily_prices", conn)
    if recent.empty:
        return
    merge_archive(data / "archived_closes.parquet", recent[["date","symbol","close"]])
    folder = data / "chart_history"
    folder.mkdir(exist_ok=True)
    recent["date"] = pd.to_datetime(recent.date)
    for year, bars in recent.groupby(recent.date.dt.year):
        merge_archive(folder / f"{year}.parquet", bars)


if __name__ == "__main__":
    update_archive(Path(__file__).resolve().parents[1] / "data")
