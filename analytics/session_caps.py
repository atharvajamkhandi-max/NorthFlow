"""NSE session market capitalisation, in crore rupees."""
from io import BytesIO
from zipfile import ZipFile, BadZipFile
import pandas as pd
import requests
import streamlit as st
from config.settings import DATA_DIR


def parse_caps(source, date):
    rows = pd.read_csv(source)
    rows.columns = rows.columns.str.strip()
    date_ok = pd.to_datetime(rows["Trade Date"].str.strip(), format="%d %b %Y").eq(date)
    listed = rows["Category"].str.strip().str.lower().eq("listed")
    equities = rows["Series"].str.strip().isin(["EQ", "BE", "BZ", "SM", "ST", "SZ"])
    rows = rows.loc[date_ok & listed & equities].copy()
    rows["symbol"] = rows["Symbol"].str.strip()
    caps = pd.to_numeric(rows["Market Cap(Rs.)"], errors="coerce") / 10_000_000
    rows["crore"] = caps.where(caps.gt(0))
    # Conflicting instruments for one symbol cannot support a threshold decision.
    groups = rows.groupby("symbol").crore
    return groups.first().where(groups.nunique().eq(1)).dropna()


@st.cache_data(ttl=300, show_spinner=False)
def session_caps(session):
    day = pd.Timestamp(session).normalize()
    name = f"mcap{day:%d%m%Y}.csv"
    local = DATA_DIR / name
    if local.exists():
        return parse_caps(local, day)
    for host in ("nsearchives.nseindia.com", "archives.nseindia.com"):
        try:
            response = requests.get(f"https://{host}/archives/equities/bhavcopy/pr/PR{day:%d%m%y}.zip",
                                    headers={"User-Agent":"Mozilla/5.0", "Referer":"https://www.nseindia.com/"}, timeout=8)
            response.raise_for_status()
            with ZipFile(BytesIO(response.content)) as archive:
                member = next(n for n in archive.namelist() if n.lower().endswith(name))
                return parse_caps(BytesIO(archive.read(member)), day)
        except (requests.RequestException, BadZipFile, StopIteration, KeyError, ValueError):
            continue
    return pd.Series(dtype=float)
