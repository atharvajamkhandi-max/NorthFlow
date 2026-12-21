"""Refresh Custom Screen listing ages without treating a first price bar as an IPO."""
from io import BytesIO
from pathlib import Path
import pandas as pd
import requests

TARGET = Path(__file__).resolve().parents[1] / "data/nse_listings.csv"
FILES = ("EQUITY_L.csv", "SME_EQUITY_L.csv")


def parse(source, sme):
    rows = pd.read_csv(source, skipinitialspace=True, encoding="latin1")
    rows.columns = rows.columns.str.strip().str.replace("_"," ",regex=False)
    result = pd.DataFrame({
        "symbol": rows["SYMBOL"].str.strip(),
        "company": rows["NAME OF COMPANY"].str.strip(),
        "listed": pd.to_datetime(rows["DATE OF LISTING"].str.strip(), format="%d-%b-%y" if sme else "%d-%b-%Y", errors="coerce"),
        "sme": sme,
    }).dropna()
    result=result[~result.symbol.str.contains(r"-RE[0-9]*$", regex=True)]
    if len(result)<100:
        raise ValueError("No valid NSE listing dates")
    return result


def publish(frames):
    data = pd.concat(frames).sort_values(["symbol","listed"]).drop_duplicates("symbol")
    tmp = TARGET.with_suffix(".tmp")
    data.to_csv(tmp, index=False)
    tmp.replace(TARGET)


if __name__ == "__main__":
    frames = []
    for file in FILES:
        prefix = "emerge/corporates/content/" if file.startswith("SME") else "content/equities/"
        response = requests.get("https://nsearchives.nseindia.com/" + prefix + file,
            headers={"User-Agent":"Mozilla/5.0","Referer":"https://www.nseindia.com/"},timeout=15)
        response.raise_for_status()
        frames.append(parse(BytesIO(response.content), file.startswith("SME")))
    publish(frames)
