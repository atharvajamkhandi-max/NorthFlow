"""Budgeted content-addressed replay. Run as python -m research.sf04.run <stage>."""

import hashlib, sys, subprocess, time, json, os
from pathlib import Path
from .library import ROOT, W, OLD


def signature(files):
    h = hashlib.sha256()
    for p in files:
        h.update(p.name.encode())
        with p.open("rb") as f:
            for b in iter(lambda: f.read(1048576), b""):
                h.update(b)
    return h.hexdigest()


def cache_info(stage):
    limit = json.loads((ROOT / "budget.json").read_text(encoding="utf-8-sig"))
    if limit["workers"] < 1 or limit["experiments"] < 3 or limit["seconds"] <= 0:
        raise RuntimeError("Insufficient budget")
    stages = ["library", "learn", "snapshot"]
    n = stages.index(stage)
    src = [ROOT / "PROTOCOL.md", ROOT / "budget.json"] + [
        ROOT / (s + ".py") for s in stages[: n + 1]
    ]
    deps = ["bars", "enriched", "dated", "continuation", "paths"] + (
        ["shadow"] if n else []
    )
    src += [OLD / (v + ".parquet") for v in deps]
    if n:
        src.extend([ROOT.parent / "sf03" / (k + ".py") for k in ["stats", "trades"]])
    if n:
        src.extend([W / "stocks.parquet", W / "sectors.parquet"])
    if n == 2:
        src.extend(
            [W / "predictions.parquet", ROOT / "models.csv", ROOT / "reliability.csv"]
        )
    key = signature(src)
    log = W / (stage + ".json")
    outputs = {
        "library": ["stocks", "sectors", "pairs"],
        "learn": ["predictions", "daily"],
        "snapshot": [],
    }
    expected = [W / (k + ".parquet") for k in outputs[stage]]
    if stage == "snapshot":
        expected = [ROOT / "terminal.json"]
    if stage == "library":
        expected.extend(
            ROOT / (v + ".csv")
            for v in [
                "patterns",
                "compression",
                "transitions",
                "failures",
                "matched",
                "frequency",
                "timing",
            ]
        )
    if stage == "learn":
        expected.extend(
            ROOT / (v + ".csv") for v in ["models", "reliability", "comparisons"]
        )
    if stage == "snapshot":
        expected.append(W / "retrieval.json")
    return key, log, expected, limit


def execute(stage):
    if stage != "library":
        parent = "learn" if stage == "snapshot" else "library"
        k, l, out, _ = cache_info(parent)
        if (
            not l.exists()
            or json.loads(l.read_text())["key"] != k
            or not all(p.exists() for p in out)
        ):
            raise RuntimeError("Missing or outdated " + parent + " stage")
    key, log, expected, limit = cache_info(stage)
    if (
        log.exists()
        and all(p.exists() for p in expected)
        and json.loads(log.read_text())["key"] == key
    ):
        print(stage, "cache hit")
        return
    start = time.monotonic()
    subprocess.run(
        [sys.executable, "-c", f"from research.sf04.{stage} import run;run()"],
        check=True,
        timeout=limit["seconds"],
        env={
            **os.environ,
            **{
                k: "1"
                for k in [
                    "OPENBLAS_NUM_THREADS",
                    "OMP_NUM_THREADS",
                    "MKL_NUM_THREADS",
                    "ARROW_NUM_THREADS",
                ]
            },
        },
    )
    log.write_text(
        json.dumps(dict(key=key, seconds=round(time.monotonic() - start, 2)))
    )
    print(log.read_text())


if __name__ == "__main__":
    execute(sys.argv[1])
