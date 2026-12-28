"""Local cache inventory. Explicit --run executes only missing stages, offline."""

import argparse
import os
import sys
import subprocess
import time
from .walk import ROOT, W, JOBS, folder, budget
from .sources import source, digest
import csv


def steps():
    years = range(2010, 2027)
    yield "prepare", [
        W / f"{k}{y}.parquet" for y in years for k in ("obs", "raw", "tail")
    ]
    yield "panel", [
        W / f"{k}.parquet"
        for k in ("sector_labels", "groups", "broad", "dated", "returns")
    ] + [W / f"labels{y}.parquet" for y in years]
    yield "walk", [folder(k) / "fits.csv" for k in JOBS]
    yield "economics", [
        folder(k) / f
        for k in JOBS
        for f in ("performance.csv", "matured.pq", "curves.csv", "daily.csv")
    ] + [ROOT / "contrasts.csv"]
    yield "evidence", [ROOT / f"{k}.csv" for k in ("common", "errors", "slices")]
    yield "diagnostics", [
        ROOT / f"{k}.csv" for k in ("learning", "leadership5", "leadership3", "gaps")
    ]
    yield "publish", [
        W / f"refit_{k}.npz" for k in ("sector", "continuation", "shadow")
    ] + [ROOT / "web" / "summary.json", ROOT / "latest.csv"]
    yield "recent", [W / "refit_broad.npz", ROOT / "recent_stock_only.csv"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if (
        budget["experiments"] != 3
        or budget["tuning"]
        or budget["workers"] != 1
        or budget["half_life"] != 126
        or budget["windows"] != [126, 252, 0]
    ):
        raise ValueError("Changed protocol requires a new release and cache.")
    if args.run:
        with (ROOT / "manifest.csv").open() as stream:
            pins = {r["file"]: r["sha256"] for r in csv.DictReader(stream)}
        for y in range(2010, 2027):
            for action in [True, False]:
                f, _ = source(y, action)
                if digest(f) != pins[f.name]:
                    raise ValueError(f.name)
    for name, files in steps():
        missing = [p for p in files if not p.is_file() or not p.stat().st_size]
        print(name, len(files) - len(missing), "/", len(files), flush=True)
        if not missing or not args.run:
            continue
        if name == "economics":
            for k in JOBS:
                if (folder(k) / "performance.csv").exists() and any(
                    p.parent == folder(k) for p in missing
                ):
                    raise RuntimeError(
                        "Partial results. Restore the original cache before continuing."
                    )
        t = time.monotonic()
        subprocess.run(
            [sys.executable, "-m", "research.sf05." + name],
            timeout=budget["max_seconds_per_stage"],
            env=dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1"),
            check=True,
        )
        if not all(p.exists() and p.stat().st_size for p in files):
            raise RuntimeError(name)
        print(name, round(time.monotonic() - t, 2), "seconds", flush=True)


if __name__ == "__main__":
    main()
