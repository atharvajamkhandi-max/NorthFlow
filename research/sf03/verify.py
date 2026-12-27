"""Extra independent month checks and an ex-date break assertion."""

from .stats import D, WORK, save
from research.sf02.sources import DOC, digest
import pandas as pd
from pypdf import PdfReader
import requests


def run():
    x = pd.read_parquet(D / "vintages.parquet")
    checks = []
    for k, month, u, num in [
        (
            "jul25",
            "2025-07-31",
            "2025/aug/31c99-most-factsheet-july-2025-passive.pdf",
            5,
        ),
        (
            "sep25",
            "2025-09-30",
            "2025/oct/6b93e-most-factsheet-september-2025-passive.pdf",
            6,
        ),
        (
            "jan26",
            "2026-01-31",
            "2026/feb/cd5cb-most-factsheet-january-2026-passive.pdf",
            5,
        ),
    ]:
        f = WORK / (k + ".pdf")
        if not f.exists():
            r = requests.get(DOC + u, timeout=30)
            r.raise_for_status()
            f.write_bytes(r.content)
        page = PdfReader(f).pages[num - 1].extract_text()
        assert "500 Index Fund" in page
        lines = page.splitlines()
        weights = x[x.as_of_date == month].groupby("industry").fund_weight_pct.sum()
        for field, label in zip(lines[-20:-10], lines[-10:]):
            value = weights[label.strip().upper()]
            checks.append(
                dict(
                    month=month,
                    industry=label,
                    difference_pp=value - float(field.strip("%")),
                    url=DOC + u + "#page=" + str(num),
                    sha256=digest(f),
                )
            )
    save("fund_checks", checks)
    q = pd.read_parquet(D / "event_review.parquet")
    event = q[(q.symbol == "ITC") & (q.date == "2025-01-06") & (q.type == "demerger")]
    assert len(event) == 1 and not event.used.any()
    print("Maximum discrepancy (pp)", max(abs(x["difference_pp"]) for x in checks))


if __name__ == "__main__":
    run()
