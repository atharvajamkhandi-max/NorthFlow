"""Render a compact, auditable scorecard from saved results."""

import pandas as pd
from .stats import OUT
from .stocks import HORIZONS, BASE


def run():
    load = lambda k: pd.read_csv(OUT / (k + ".csv"))
    t = load("trades")
    p = load("primary")
    contrasts = load("contrasts")
    ci = load("absolute_ci")
    regime = load("regimes")
    out = [
        "# SF03 · Strategy scorecards",
        "",
        "Use with the [research report](README.md). All three tests use candidate-day observations from July 2025 through September 2026. Primary comparisons weight dates equally. Trade summaries weight observed trades equally. Early and later are separate replay windows. A hit is an entry-relative high touch. The mean time in parentheses counts trading sessions among hits only, with entry day equal to one.",
        "",
    ]

    def table(head, rows):
        out.extend(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)])
        for r in rows:
            out.append("| " + " | ".join(map(str, r)) + " |")
        out.append("")

    def pct(v):
        return f"{v:.2%}"

    def pp(v):
        return f"{v*100:+.2f}"

    for k, h in HORIZONS.items():
        allrows = t[(t.strategy == k) & (t.window == "all")]
        z = allrows[allrows.h == h]
        m = z[z.model == "sf03"].iloc[0]
        c = ci[(ci.strategy == k) & (ci.model == "sf03")].iloc[0]
        a = p[(p.strategy == k) & p.holm.notna()].iloc[0]
        v = contrasts[(contrasts.strategy == k) & (contrasts.comparison == "A")].iloc[0]
        out.extend(
            [
                f"## {k.title()} · {h} sessions",
                "",
                f"{m.signals:.0f} picks on {m.dates:.0f} dates, {m.fills:.0f} measured exits. SF03 date-weighted net {pct(c.delta)}, 95% block interval {pct(c.low)} to {pct(c.high)}. Compared with SF02 {BASE[k]} the change was {pp(a.delta)} percentage points ({pp(a.low)} to {pp(a.high)}, Holm p = {a.holm:.4f}). Compared with reconstructed v3.2 the change was {pp(v.delta)} points ({pp(v.low)} to {pp(v.high)}, diagnostic only).",
                "",
                f'Gross mean {pct(m.gross)}. Net at 30, 60 and 100 basis points was {pct(m.net30bp)}, {pct(m.net)} and {pct(m.net100bp)}. Next-close entry returned {pct(m.delayed)}. Gross relative returns were {pp(m.vsSector)} points versus eligible sector peers and {pp(m.vsMarket)} points versus the eligible market. Mean favorable and adverse excursions were {pct(m.mfe)} and {pct(m.mae)}. Median net {pct(m["median"])}. Net positive on {pct(m.positive)} of measured exits.',
                "",
            ]
        )
        table(
            ["Model", "Net payoff", "7% touch", "MAE", "Max DD", "Sharpe", "Sortino"],
            [
                [
                    r.model,
                    pct(r.net),
                    pct(r.hit7),
                    pct(r.mae),
                    pct(r.maxDD),
                    round(r.sharpe, 2),
                    round(r.sortino, 2),
                ]
                for r in z.sort_values("net", ascending=False).itertuples()
            ],
        )
        levels = [3, 5, 7, 10, 15, 20]
        table(
            ["Hold", "Measured", "Net"] + [f"{n}% (days)" for n in levels],
            [
                [r.h, r.fills, pct(r.net)]
                + [
                    f'{pct(getattr(r,"hit"+str(n)))} ({getattr(r,"time"+str(n)):.1f})'
                    for n in levels
                ]
                for r in allrows[allrows.model == "sf03"].sort_values("h").itertuples()
            ],
        )
        table(
            ["Stop", "7% first", "Tied bar", "Net payoff"],
            [
                [
                    str(n) + "%",
                    pct(m["win" + str(n)]),
                    pct(m["tie" + str(n)]),
                    pct(m["sl" + str(n)]),
                ]
                for n in [3, 5, 7]
            ],
        )
        table(
            ["Regime", "Picks", "Net", "7% touch", "MAE"],
            [
                [
                    "Rising" if r.rising else "Flat or declining",
                    r.picks,
                    pct(r.net),
                    pct(r.hit7),
                    pct(r.mae),
                ]
                for r in regime[
                    (regime.strategy == k) & (regime.model == "sf03")
                ].itertuples()
            ],
        )
    s = load("sectors")
    out += [
        "## Sector prediction",
        "",
        "Top three outside the upper quartile, equally weighted by date. Sector outcomes are descriptive close returns before costs. The top-quartile column measures entry based on the trailing 20-day rank five sessions later.",
        "",
    ]
    table(
        ["Universe", "Ranking", "2D", "3D", "4D", "5D", "7D", "10D", "Top quartile"],
        [
            [r.dataset, r.model]
            + [pct(getattr(r, "f" + str(n))) for n in [2, 3, 4, 5, 7, 10]]
            + [pct(r.top)]
            for r in s[
                (s.period == "all")
                & (s.pool == "outside")
                & s.model.isin(
                    [
                        "emerging",
                        "momentum",
                        "short",
                        "ridge",
                        "acceleration",
                        "durable",
                    ]
                )
            ].itertuples()
        ],
    )
    (OUT / "SCORECARDS.md").write_text("\n".join(out), encoding="utf8")


if __name__ == "__main__":
    run()
