"""Incrementally extend the existing SF02 pin. Never overwrite previous evidence."""

from research.sf02.sources import HF, D, CACHE, PIT, digest
import requests, json, time, sys
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).parent
W = CACHE / "sf05"
W.mkdir(exist_ok=True, parents=True)
budget = json.loads((ROOT / "budget.json").read_text())


def source(year, action):
    path = (
        f"actions/nse_{year}.parquet"
        if action
        else f"nse/year={year}/nse_{year}.parquet"
    )
    name = path.replace("/", "_")
    return (
        (D if year >= 2024 else W) / name,
        "https://huggingface.co/datasets/tejhq/indian-markets/resolve/"
        + HF
        + "/"
        + path,
    )


def fetch(years):
    start = time.monotonic()
    log = W / "downloads.json"
    records = json.loads(log.read_text()) if log.exists() else {}
    for year in years:
        for action in [True, False]:
            f, url = source(year, action)
            if f.exists():
                if f.name in records:
                    assert digest(f) == records[f.name]["sha256"]
                continue
            assert (
                year < 2024
                and len(records) < budget["new_public_files"]
                and time.monotonic() - start < budget["max_seconds_per_stage"]
            )
            tmp = f.with_suffix(".part")
            if tmp.exists():
                import pyarrow.parquet as pq

                with pq.ParquetFile(tmp) as test:
                    rows = test.metadata.num_rows
                tmp.replace(f)
                records[f.name] = dict(
                    url=url, sha256=digest(f), rows=rows, bytes=f.stat().st_size
                )
                log.write_text(json.dumps(records))
                continue
            with requests.get(url, timeout=60, stream=True) as r:
                if r.status_code != 200:
                    print(year, action, r.status_code, flush=True)
                    continue
                tmp = f.with_suffix(".part")
                with tmp.open("wb") as dst:
                    for chunk in r.iter_content(262144):
                        dst.write(chunk)
                import pyarrow.parquet as pq

                p = pq.ParquetFile(tmp)
                assert ("ex_date" if action else "close") in p.schema.names
                rows = p.metadata.num_rows
                p.close()
                tmp.replace(f)
                records[f.name] = dict(
                    url=url, sha256=digest(f), rows=rows, bytes=f.stat().st_size
                )
                log.write_text(json.dumps(records))
        print(
            year, "files", len(records), round(time.monotonic() - start, 1), flush=True
        )


if __name__ == "__main__":
    fetch([int(v) for v in sys.argv[1:]])
