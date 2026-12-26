"""Generate a portable, static research dashboard without changing production."""

import json
import pandas as pd
from .engine import OUT, CACHE


def build():
    s = pd.read_parquet(CACHE / "sf_sectors.parquet").sort_values("date")
    day = s.date.max()
    snap = s[s.date == day].sort_values("strength", ascending=False)
    latest = pd.read_csv(OUT / "latest.csv")
    assert latest.date.eq(day.strftime("%Y-%m-%d")).all()
    paths = {}
    for name, g in s.groupby("sector"):
        paths[name] = (
            g.tail(63)
            .assign(date=lambda x: x.date.dt.strftime("%d %b"))[
                ["date", "ex20Rank", "breadth", "state"]
            ]
            .round(4)
            .values.tolist()
        )

    def rows(x, cols):
        return json.loads(x[cols.split()].to_json(orient="records", double_precision=5))

    payload = {
        "day": str(day.date()),
        "history": paths,
        "sectors": rows(
            snap, "sector strength state m5 m20 breadth diffusion members rankChange"
        ),
        "stocks": rows(
            latest,
            "symbol strategy sector impulse tight3 dry recovery lag rs3 sector_rank combined",
        ),
        "test": rows(
            pd.read_csv(OUT / "stock.csv").query("period=='later'"),
            "strategy model picks complete h20_7 open20net60",
        ),
    }
    data = json.dumps(payload, allow_nan=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    (OUT / "radar.html").write_text(
        (OUT / "template.html").read_text(encoding="utf8").replace("/*PAYLOAD*/", data),
        encoding="utf8",
    )


if __name__ == "__main__":
    build()
