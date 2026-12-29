"""Attach an authorized provider's point-in-time evidence to a private staging export."""

import json
import argparse
from pathlib import Path
from .pipeline import atomic, digest, encode, identities, load_inputs, trading
from datetime import date, timedelta


def attach(folder, evidence):
    data = folder / "data"
    db = folder / "market_flow.db"
    raw = (data / "market.json").read_bytes()
    d = json.loads(raw)["day"]
    # Trust belongs to the protected producer, never infer issuer or event coverage.
    info = json.loads(evidence.read_bytes())
    if info["day"] != d or info["complete"] is not True or not info["source"]:
        raise ValueError("Provider coverage not established")
    info.update(marketSHA=digest(raw), dbSHA=digest(db.read_bytes()))
    days = []
    x = date.fromisoformat(d)
    while len(days) < 24:
        if trading(x):
            days.insert(0, str(x))
        x -= timedelta(days=1)
    identities(json.loads(raw)["rows"], info, days, False)
    manifest = data / "integrity.json"
    if manifest.exists():
        if json.loads(manifest.read_bytes()) != info:
            raise ValueError("Conflicting evidence")
    else:
        atomic(manifest, encode(info), True)
    load_inputs(data, db, d, False)
    return "approved-close-" + d


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("evidence", type=Path)
    args = cli.parse_args()
    print(attach(args.folder, args.evidence))
