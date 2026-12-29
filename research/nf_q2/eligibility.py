"""Last-year eligibility sensitivity. New labels only for previously unmeasured picks."""

import numpy as np
import pandas as pd
from .combined import emit, CACHE, OUT
from research.nf_quant.study import SF, read, panel, KEY, SAVE
from research.nf_oss.paths import ROOT, measure
from research.nf_quant.engine import choose


def study():
    days = read(SF / "returns.parquet").index
    dates = days[days >= "2025-07-01"]
    p = pd.concat([read(SF / f"raw{y}.parquet") for y in [2025, 2026]])
    prev = pd.concat(
        [
            read(
                ROOT / f"sf02/nse_year={y}_nse_{y}.parquet",
                KEY + ["prev_close", "isin"],
            )
            for y in [2025, 2026]
        ]
    )
    prev.date = pd.to_datetime(prev.date)
    p = p[p.date.isin(dates)].merge(
        prev.drop_duplicates(KEY, keep=False), how="left", on=KEY, validate="one_to_one"
    )
    symbols = pd.Index(sorted(p.symbol.unique()))

    def mat(col):
        return p.pivot(index="date", columns="symbol", values=col).reindex(
            index=dates, columns=symbols
        )

    c, h, l, v, t, ref, f = map(
        mat, ["close", "high", "low", "volume", "turnover", "prev_close", "factor"]
    )
    valid = c.gt(0) & h.ge(c) & l.gt(0) & l.le(c) & v.gt(0) & t.gt(0)
    issuer = mat("isin")
    contiguous = (
        (c / c.shift() - 1).abs().le(0.25)
        & (ref / c.shift() - 1).abs().le(0.01)
        & issuer.eq(issuer.shift())
    )
    clean = valid.rolling(24).sum().eq(24) & contiguous.rolling(23).sum().eq(23)
    liquid = t.rolling(20).mean().ge(1e7) & c.ge(10)
    ok = clean & mat("eq").eq(True) & liquid
    known = mat("sector").notna()
    continuation = (c.shift(3) / c.shift(23) >= 1.05) & (
        c / h.rolling(23).max() >= 0.85
    )
    mom = c / c.shift(15) - 1
    saved = read(SAVE / "ranked.parquet")
    saved = saved[saved.date >= "2025-10-01"]
    old = panel("continuation").set_index(KEY)
    picks = []

    def add(day, group, kind, names):
        picks.extend((day, s, group, kind) for s in names)

    for k, field in [("momentum", "baseline_rank"), ("discovery", "freshMom_rank")]:
        for day, a in saved[saved[field].notna()].groupby("date"):
            add(day, "strict", k, a.symbol)
    counts = []
    for group, mask in [("dated24", ok & known), ("unrestricted24", ok)]:
        last = {}
        for day in sorted(saved.date.unique()):
            j = dates.get_loc(day)
            m = mask.loc[day] & continuation.loc[day]
            ordered = (
                mom.loc[day, m]
                .sort_values(ascending=False, kind="stable")
                .index.tolist()
            )
            add(day, group, "momentum", ordered[:5])
            add(day, group, "discovery", choose(ordered, last, j, True))
            counts.append(
                dict(
                    day=day,
                    group=group,
                    eligible=int(mask.loc[day].sum()),
                    qualified=len(ordered),
                    missingSector=int((m & ~known.loc[day]).sum()),
                    belowGate=int(
                        (
                            clean.loc[day] & ~liquid.loc[day] & continuation.loc[day]
                        ).sum()
                    ),
                )
            )
    z = pd.DataFrame(picks, columns=KEY + ["universe", "model"])
    labels = z[KEY].drop_duplicates().set_index(KEY)
    labels = labels.join(old[["mfe", "mae", "t7", "t10", "end"]])
    new = ~labels.index.isin(old.index)
    i = dates.get_indexer(labels.index.get_level_values(0)[new])[:, None] + np.arange(
        21
    )
    j = symbols.get_indexer(labels.index.get_level_values(1)[new])[:, None]
    validPath = valid & mat("breaks").eq(False) & f.gt(0)
    data = measure(*[a.to_numpy()[i, j] for a in [c, h, l, f, validPath]])
    for col in labels:
        labels.loc[new, col] = data[col]
    z = z.merge(labels.reset_index(), on=KEY, validate="many_to_one")
    z.to_parquet(CACHE / "eligibility.parquet")
    rows = []
    for (k, m), a in z.groupby(["universe", "model"]):
        b = a.dropna(subset="mfe")
        daily = pd.DataFrame(counts)
        daily = daily[daily.group == k]
        orig = z[(z.model == m) & (z.universe == "strict")]
        rows.append(
            dict(
                universe=k,
                model=m,
                n=len(a),
                complete=len(b),
                days=a.date.nunique(),
                overlap=len(orig.merge(a, on=KEY)),
                eligible=daily.eligible.mean(),
                qualified=daily.qualified.mean(),
                unclassified=daily.missingSector.mean(),
                belowGate=daily.belowGate.mean(),
                mean=b.mfe.mean(),
                median=b.mfe.median(),
                hit7=b.t7.notna().mean() * 100,
                hit10=b.t10.notna().mean() * 100,
                first7=b.t7.mean(),
                low=b.mae.mean(),
                end=b.end.mean(),
            )
        )
    emit("eligibility", rows)
    print(len(labels), new.sum())


if __name__ == "__main__":
    study()
