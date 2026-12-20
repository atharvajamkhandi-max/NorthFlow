"""Privately reconcile final NSE cash-market bars with Upstox daily history."""

import argparse
import csv
import hashlib
import io
import json
import os
import zipfile
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, build_opener

from providers.upstox_quotes import _NoRedirect

SERIES = {"EQ", "BE", "BZ", "SM", "ST", "SZ", "DR"}
NSE_FIELDS = ("OpnPric", "HghPric", "LwPric", "ClsPric", "TtlTradgVol")
FIELDS = ("open", "high", "low", "close", "volume")


def get_bytes(url, token=None):
    headers = {"User-Agent": "NorthFlow/1.0", "Accept": "*/*"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with build_opener(_NoRedirect).open(Request(url, headers=headers), timeout=20) as response:
        return response.read()


def read_final_bars(data, day):
    bars = {}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        member, = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        with archive.open(member) as stream:
            for row in csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8-sig")):
                if row["TradDt"] != day.isoformat():
                    raise ValueError("Final archive contains an unexpected trading date.")
                if row["SctySrs"] in SERIES and row["ISIN"]:
                    bars.setdefault(row["ISIN"], []).append(row)
    if not bars:
        raise ValueError("No eligible NSE records in final archive.")
    return bars


def audit_instrument(day, rows, token):
    reference = rows[0]
    isin = reference["ISIN"]
    result = {"date": day.isoformat(), "isin": isin, "symbol": reference["TckrSymb"],
              "series": reference["SctySrs"], "status": "", "fields": ""}
    if len(rows) != 1:
        return dict(result, status="ambiguous_nse_series")
    key = quote("NSE_EQ|" + isin, safe="")
    url = f"https://api.upstox.com/v3/historical-candle/{key}/days/1/{day}/{day}"
    try:
        payload = json.loads(get_bytes(url, token), parse_float=Decimal)
        if payload.get("status") != "success":
            return dict(result, status="provider_error")
        candles = [v for v in payload["data"]["candles"] if v[0][:10] == day.isoformat()]
        if len(candles) != 1:
            return dict(result, status="missing_candle" if not candles else "duplicate_candle")
        values = candles[0][1:6]
        if len(values) != len(FIELDS):
            return dict(result, status="invalid_candle")
        different = []
        for field, nse_field, value in zip(FIELDS, NSE_FIELDS, values):
            tolerance = Decimal("0") if field == "volume" else Decimal("0.005")
            if abs(Decimal(reference[nse_field]) - Decimal(value)) > tolerance:
                different.append(field)
        return dict(result, status="different" if different else "match", fields=",".join(different))
    except HTTPError as error:
        if error.code in (401, 403, 429):
            raise RuntimeError(f"Upstox returned HTTP {error.code}. Audit incomplete.") from None
        return dict(result, status=f"http_{error.code}")
    except (URLError, TimeoutError, ValueError, KeyError, ArithmeticError, TypeError):
        return dict(result, status="unavailable_or_invalid")


def select_sample(bars, count, day):
    # Equal sampling from both halves of the session's traded-value distribution.
    ordered = sorted(bars, key=lambda isin: (Decimal(bars[isin][0]["TtlTrfVal"]), isin))
    middle = len(ordered) // 2
    def rank(isin):
        return hashlib.sha256(f"{day}/{isin}".encode()).digest()
    return (sorted(ordered[:middle], key=rank)[:count // 2] +
            sorted(ordered[middle:], key=rank)[:(count + 1) // 2])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=date.fromisoformat)
    parser.add_argument("--sample", type=int, default=160, choices=range(2, 501), metavar="2..500")
    parser.add_argument("--output", type=Path, required=True, help="Private local CSV output path")
    args = parser.parse_args()
    day = args.session
    url = f"https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{day:%Y%m%d}_F_0000.csv.zip"
    try:
        bars = read_final_bars(get_bytes(url), day)
    except HTTPError as error:
        parser.exit(2, f"Final NSE archive unavailable for {day} (HTTP {error.code}).\n")
    token = os.environ.get("UPSTOX_ANALYTICS_TOKEN")
    rows = [audit_instrument(day, bars[isin], token) for isin in select_sample(bars, args.sample, day)]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as report:
        writer = csv.DictWriter(report, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(day, dict(Counter(row["status"] for row in rows)))
    return int(any(row["status"] != "match" for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
