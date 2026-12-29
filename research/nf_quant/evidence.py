"""Small summaries from the frozen historical run for the private UI."""

import json
import pandas as pd
from pathlib import Path

P = Path(__file__).parent / "results"


def export():
    x = pd.read_csv(P / "segments.csv")
    result = {}
    for model, name in [("baseline", "continuation"), ("freshMom", "discovery")]:
        a = x[(x.model == model) & (x.split == "phase")].set_index("group")
        result[name] = (
            a[
                [
                    "complete",
                    "mean",
                    "median",
                    "adverse",
                    "hit5",
                    "hit7",
                    "hit10",
                    "time7",
                    "hold7",
                    "q25",
                    "q75",
                ]
            ]
            .round(2)
            .to_dict("index")
        )
    (P / "reference.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    export()
