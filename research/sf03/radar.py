"""Build the research-only HTML with explicit feature whitelist and date cut."""

import json
import pandas as pd
from .stats import WORK, OUT, END


def payload():
    d = pd.read_parquet(WORK / "dated.parquet")
    dates = sorted(d.loc[d.date <= END, "date"].unique())[-90:]
    d = d[d.date.isin(dates)].copy()
    d["rank"] = d.groupby("date").momentum.rank(ascending=False)
    fields = [
        "momentum",
        "emerging",
        "acceleration",
        "rank",
        "breadth",
        "share",
        "transition",
        "m5",
        "durable",
    ]
    groups = {}
    for k, g in d.groupby("sector"):
        x = g.set_index("date").reindex(dates)
        if pd.isna(x.iloc[-1].momentum):
            continue
        groups[k] = json.loads(x[fields].round(5).to_json(orient="values"))
    stocks = {}
    for key in ["continuation", "shadow", "reversal"]:
        a = pd.read_parquet(WORK / (key + ".parquet"))
        a = a[a.date == END].sort_values("sf03", ascending=False)
        assert set(a.sector) <= set(groups) and a.symbol.is_unique
        fields = "symbol industry sector sf03 impulse retQuality range3 gap closure spa recovery higherLow downside".split()
        stocks[key] = json.loads(
            a[fields].to_json(orient="records", double_precision=5)
        )
    return dict(
        dates=[str(pd.Timestamp(x).date()) for x in dates], series=groups, stocks=stocks
    )


def run():
    raw = json.dumps(payload(), allow_nan=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    (OUT / "radar.html").write_text(
        (OUT / "radar.template").read_text(encoding="utf8").replace("/*INPUT*/", raw),
        encoding="utf8",
    )


if __name__ == "__main__":
    run()
