"""Read-only Upstox quote snapshots. Run with python -m providers.upstox_quotes."""

import argparse
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_quotes(instrument_keys, *, access_token=None):
    """Return the latest snapshot for every requested key, or fail explicitly."""
    keys = list(dict.fromkeys(instrument_keys))
    if not 1 <= len(keys) <= 500 or any(not k or "," in k for k in keys):
        raise ValueError("Supply 1 to 500 distinct Upstox instrument keys.")
    token = (os.getenv("UPSTOX_ANALYTICS_TOKEN", "") if access_token is None else access_token).strip()
    if not token:
        raise RuntimeError("Set UPSTOX_ANALYTICS_TOKEN in the server environment.")
    query = urlencode({"instrument_key": ",".join(keys)})
    request = Request(
        f"https://api.upstox.com/v3/market-quote/ltp?{query}",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json", "User-Agent": "NorthFlow/1.0"},
    )
    try:
        with build_opener(_NoRedirect).open(request, timeout=15) as response:
            payload = json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Upstox quote request returned HTTP {exc.code}.") from None
    except (URLError, TimeoutError, ValueError) as exc:
        raise RuntimeError("Could not read the Upstox quote response.") from exc
    if payload.get("status") != "success" or not isinstance(payload.get("data"), dict):
        raise RuntimeError("Upstox did not return a quote snapshot.")
    quotes = {
        quote["instrument_token"]: {"symbol": symbol, **quote}
        for symbol, quote in payload["data"].items()
        if isinstance(quote, dict) and quote.get("instrument_token") in keys
        and isinstance(quote.get("last_price"), (int, float))
    }
    missing = set(keys) - quotes.keys()
    if missing:
        raise RuntimeError("Missing quotes for " + ", ".join(sorted(missing)))
    return quotes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fetch current Upstox quote snapshots.")
    parser.add_argument("instrument_keys", nargs="+", help="e.g. NSE_EQ|INE002A01018")
    try:
        print(json.dumps(fetch_quotes(parser.parse_args().instrument_keys), indent=2))
    except (ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
