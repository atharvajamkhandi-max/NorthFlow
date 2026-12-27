"""Offline comparison of frozen research outputs. No quotes or model calls on open."""

from .sources import OUT
import json, csv


def build():
    with (OUT / "ranking.csv").open() as f:
        rows = list(csv.DictReader(f))
    html = (OUT / "report.template").read_text(encoding="utf8")
    (OUT / "report.html").write_text(
        html.replace("/*DATA*/", json.dumps(rows).replace("<", "\\u003c")),
        encoding="utf8",
    )


if __name__ == "__main__":
    build()
