"""Reconcile numbered methods without copying the external formula text."""

from .sources import OUT, D
import csv, re, html


def run():
    s = (D / "formulas.html").read_text(encoding="utf8")
    families = [
        "returns",
        "volatility",
        "normalization",
        "dependence",
        "factor regression",
        "stationarity",
        "spread process",
        "momentum",
        "state estimation",
        "portfolio risk",
        "sizing",
        "tail risk",
        "market microstructure",
        "market making",
        "derivatives",
        "validation",
        "costs",
    ]
    used = {
        "1.1": "simple returns",
        "1.2": "log changes",
        "2.1": "volatility",
        "2.3": "ewma",
        "3.1": "train scaling",
        "4.1": "rolling covariance",
        "5.1": "two factor residual",
        "5.2": "factor loadings",
        "8.1": "moving average",
        "8.3": "momentum ranks",
        "9.1": "Kalman prediction",
        "9.2": "Kalman update",
        "16.1": "next open",
        "16.2": "BH adjustment",
        "16.6": "purged quarters",
        "17.1": "cost scenarios",
    }
    rows = []
    for tag in re.findall("<h3[^>]*>(.*?)</h3>", s):
        m = re.match(r"(\d+)\.(\d+)", html.unescape(re.sub("<.*?>", "", tag)))
        if not m:
            continue
        ref = m[0]
        n = int(m[1])
        reason = "Pending controlled test"
        if n in (13, 14, 15):
            reason = "No quote, intraday or option history"
        if n in (10, 11, 12):
            reason = "Requires portfolio exposure simulation"
        rows.append(
            (
                ref,
                families[n - 1],
                used.get(ref, reason),
                "implemented" if ref in used else "deferred",
                "no",
            )
        )
    assert len(set(row[0] for row in rows)) == 70
    with (OUT / "methods.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            ["OpenVibes ID", "role", "usage or prerequisite", "status", "approved"]
        )
        w.writerows(rows)


if __name__ == "__main__":
    run()
