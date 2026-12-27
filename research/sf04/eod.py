"""Offline handoff for an approved, pre-frozen research cohort. No scheduling."""

import argparse, json, datetime as dt
from pathlib import Path
import numpy as np
import pandas as pd
from .library import S1, G1
from .learn import retrieve
from . import ledger
from .run import signature


def contract_code():
    root = Path(__file__).parent
    return signature(
        [root / f for f in ("ledger.py", "eod.py", "library.py", "learn.py", "run.py")]
    )


def capture(j, packet, archive):
    cfg = j.contract
    day = packet["session"]
    h = cfg["h"]
    sector = cfg["pool"] == "sector"
    if cfg["pool"] not in ("sector", "continuation", "shadow") or h != (
        20 if cfg["pool"] == "continuation" else 5
    ):
        raise ValueError("Pool contract")
    # The approved calendar must enumerate the entire SF03 reserve from January.
    reserved = [d for d in cfg["sessions"] if d >= "2027-01-01"]
    if (
        len(reserved) <= 146
        or reserved[0][:7] != "2027-01"
        or cfg["start"] <= reserved[145]
    ):
        raise ValueError("Reserved SF03 dates")
    if (
        day < cfg["start"]
        or day > cfg["last"]
        or day <= j.read("freeze")[0]["recorded"][:10]
    ):
        raise ValueError("No pre-outcome freeze")
    t = dt.datetime.fromisoformat(packet["available_at"])
    if (
        t.tzinfo is None
        or t.astimezone(ledger.IST).date().isoformat() != day
        or t.astimezone(ledger.IST).time() < dt.time(15, 30)
        or t > ledger.now()
    ):
        raise ValueError("Late or invalid vintage")
    if (
        contract_code() != cfg["source_hash"]
        or signature([archive]) != cfg["library_hash"]
    ):
        raise ValueError("Unfrozen inputs")
    a = pd.read_parquet(archive)
    if not (a.matured < cfg["start"]).all() or a.y.isna().any() or not a.id.is_unique:
        raise ValueError("Ineligible historical library")
    if not packet.get("vintage"):
        raise ValueError("Missing source")
    signals = {}
    fields = G1 if sector else S1
    name = "sector" if sector else "symbol"
    universe = packet["universe"]
    if packet["quality"] != "ok":
        signals = {
            s: dict(
                features=[],
                selected=False,
                reason="Inputs unavailable",
                score=None,
                expected=None,
                analogues=[],
            )
            for s in universe
        }
    elif universe:
        x = pd.DataFrame(packet["rows"])
        if (
            not (x.date == day).all()
            or set(x[name]) != set(universe)
            or not x[name].is_unique
            or x.pos.nunique() != 1
        ):
            raise ValueError("Incomplete as-of feed")
        if not np.isfinite(x[fields].to_numpy(float)).all():
            raise ValueError("Missing observations")
        refs, dist = retrieve(a, x, fields, h)
        for i, s in enumerate(x[name]):
            ids = refs[i][refs[i] >= 0]
            z = a.iloc[ids]
            mean = lambda v, w: float((v.sum() + 12 * w.mean()) / (len(z) + 12))
            signals[s] = dict(
                features=fields,
                feature_hash=ledger.digest(x.iloc[i][fields].astype(float).tolist()),
                score=mean(z.y, a.y),
                reason="Insufficient history" if len(z) < 8 else "Watchlist",
                selected=False,
                expected=dict(
                    h=h,
                    net=mean(z.y, a.y),
                    positive_frequency=mean(z.y > 0, a.y > 0),
                    loss=mean(z.y.clip(upper=0), a.y.clip(upper=0)),
                ),
                analogues=[
                    dict(id=r.id, matured=r.matured, distance=float(dist[i, l]))
                    for l, r in enumerate(z.itertuples())
                ],
            )
        candidates = sorted(signals, key=lambda s: (-signals[s]["score"], s))[
            : 3 if sector else 5
        ]
        for s in candidates:
            sig = signals[s]
            if len(sig["analogues"]) >= 8 and sig["score"] > (
                0.001 if sector else 0.005
            ):
                sig.update(selected=True, reason="Research threshold")
    return j.record(
        day,
        dict(
            source=packet["vintage"],
            available=packet["available_at"],
            hash=ledger.digest(packet),
        ),
        universe,
        signals,
        packet["quality"] if universe else "Empty universe",
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("action", choices=["freeze", "record", "mature", "verify"])
    args = p.parse_args()
    load = lambda f: json.loads((args.folder / f).read_text(encoding="utf-8"))
    cfg = load("contract.json")
    if (
        args.action != "freeze"
        and not (args.folder / "research_sf04" / "journal.sqlite").is_file()
    ):
        raise ValueError("Freeze first")
    j = ledger.Journal(args.folder, cfg)
    if args.action == "record":
        capture(j, load("packet.json"), args.folder / "library.parquet")
    if args.action == "mature":
        j.mature(**load("outcomes.json"))
    print(j.verify())


if __name__ == "__main__":
    main()
