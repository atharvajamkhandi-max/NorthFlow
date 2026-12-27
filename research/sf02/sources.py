"""Public source snapshots. Only derived diagnostics go into Git."""

from pathlib import Path
import os, hashlib, subprocess, concurrent.futures
import pandas as pd

OUT = Path(__file__).parent
CACHE = Path(os.environ.get("NORTHFLOW_REPLAY_DIR", "replay_cache"))
D = CACHE / "sf02"
D.mkdir(exist_ok=True, parents=True)
PIT = D / "nifty-pit-universe"
REV = "2cb41455d07418748f9bfce2039ca6d241fab011"
HF = "8fe79fc663f3a195573417f6c3cd66fe5e1795fb"
DOC = "https://www.motilaloswalmf.com/content/dam/motilal-mf/downloads/mf/factsheet/"
PDF = {
    "mar25.pdf": "2025/apr/d4801-most-factsheet-march-2025-passive.pdf",
    "aug25.pdf": "2025/sep/deb0e-most-factsheet-august-2025-passive.pdf",
    "jun26.pdf": "2026/jul/Factsheet%20June%202026%20Passive1.pdf",
}


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def fetch(pair):
    import requests

    k, url = pair
    target = D / k
    if not target.exists():
        r = requests.get(url, timeout=90)
        r.raise_for_status()
        if k.endswith(".parquet"):
            assert r.content[:4] == b"PAR1"
        if k.endswith(".pdf"):
            assert r.content[:4] == b"%PDF"
        target.write_bytes(r.content)
    return dict(file=k, sha256=digest(target), source=url)


def run():
    if not PIT.exists():
        subprocess.run(
            [
                "git",
                "clone",
                "--filter=blob:none",
                "--no-checkout",
                "https://github.com/prathmeshgupta/nifty-pit-universe.git",
                str(PIT),
            ],
            check=True,
        )
        subprocess.run(["git", "-C", str(PIT), "checkout", "--detach", REV], check=True)
    assert (
        subprocess.check_output(["git", "-C", str(PIT), "rev-parse", "HEAD"])
        .decode()
        .strip()
        == REV
    )
    urls = {k: DOC + u for k, u in PDF.items()}
    urls["formulas.html"] = "https://openvibes.si/quant-math"
    paths = [
        f"actions/{e}_{n}.parquet" for e in ["nse", "bse"] for n in range(2024, 2027)
    ] + [f"nse/year={n}/nse_{n}.parquet" for n in range(2024, 2027)]
    urls.update(
        {
            f.replace(
                "/", "_"
            ): "https://huggingface.co/datasets/tejhq/indian-markets/resolve/"
            + HF
            + "/"
            + f
            for f in paths
        }
    )
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(fetch, urls.items()))
    for f in sorted((PIT / "output").glob("*.parquet")):
        rows.append(
            dict(
                file=f.name,
                source="https://github.com/prathmeshgupta/nifty-pit-universe/tree/"
                + REV,
                sha256=digest(f),
            )
        )
    pd.DataFrame(rows).to_csv(OUT / "sources.csv", index=False)
    from pypdf import PdfReader

    for k in PDF:
        for i, page in enumerate(PdfReader(D / k).pages[:10]):
            t = page.extract_text()
            if "500 Index Fund" in t and ("HDFC Bank" in t or "HDFC BANK" in t):
                (D / (k + ".txt")).write_text(t, encoding="utf8")
                print(k, i + 1)
                break


if __name__ == "__main__":
    run()
