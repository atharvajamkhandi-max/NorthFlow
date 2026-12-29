"""Recombine saved positions without training or changing Q1 forecasts."""

from collections import defaultdict
import json, time
from pathlib import Path
import numpy as np
import pandas as pd
from research.nf_quant.study import (
    SAVE,
    panel,
    read,
    RUN,
    KEY,
    summary,
    disjoint,
    paired,
    holm,
    select,
)

HERE = Path(__file__).parent
OUT = HERE / "results"
CACHE = SAVE.parent / "q2"


def emit(name, data):
    pd.DataFrame(data).to_csv(OUT / (name + ".csv"), index=False, float_format="%.7g")


def ordered(x):
    result = defaultdict(list)
    history = defaultdict(dict)
    pct = x.groupby("pos").baseline.rank(pct=True)
    old = pct.set_axis(pd.MultiIndex.from_frame(x[["pos", "symbol"]]))
    prev = old.reindex(pd.MultiIndex.from_arrays([x.pos - 3, x.symbol]))
    improving = dict(zip(x.index, pct.to_numpy() > prev.to_numpy()))
    for t, g in x.sort_values(
        ["pos", "baseline", "symbol"], ascending=[True, False, True]
    ).groupby("pos"):
        ids = g.index.tolist()
        symbols = g.symbol.to_dict()

        def fresh(model):
            return sorted(
                ids,
                key=lambda i: (
                    t - history[model].get(symbols[i], -999) <= 20,
                    model == "timing" and not improving[i],
                ),
            )

        m = ids[:5]
        f = fresh("D5")
        d = f[:5]
        assert set(d) == set(g.index[g.freshMom_rank.notna()])
        assert set(m) == set(g.index[g.baseline_rank.notna()])
        union = list(dict.fromkeys(m + d))
        split = ids[:3] + [i for i in fresh("mix5") if i not in m[:3]][:2]
        for k, v in dict(
            M5=m,
            D5=d,
            mix5=split,
            union=union,
            dual=[i for i in m if i in d],
            fill10=list(dict.fromkeys(union + f))[:10],
            M10=ids[:10],
            D10=fresh("D10")[:10],
            timing=fresh("timing")[:5],
        ).items():
            result[k].extend(v)
            history[k].update({symbols[i]: t for i in v})
    return result


def coverage(a, p):
    z = pd.merge_asof(
        a.rename(columns={"pos": "anchor"}),
        p[["pos", "symbol"]].sort_values("pos"),
        by="symbol",
        left_on="anchor",
        right_on="pos",
        direction="forward",
    )
    return (z.touch - z.pos).where(z.pos < z.touch)


def evaluate(x, a):
    ids = ordered(x)
    for name, col in [
        ("frozen", "frozen_rank"),
        ("stockOnly", "stockOnly_rank"),
        ("expanding", "expanding_rank"),
        ("decay", "decay_rank"),
    ]:
        ids[name] = x.index[x[col].notna()].tolist()
    pos = x.pos.unique()
    rows, split, leads, byday = [], [], {}, {}
    day = pd.DataFrame(index=pos)
    saved = x[KEY + ["pos"]].copy()
    for name, idx in ids.items():
        p = x.loc[idx].copy()
        assert not p.duplicated(KEY).any()
        saved[name] = x.index.isin(idx)
        day[name] = p.groupby("pos").size().reindex(pos, fill_value=0)
        lead = leads[name] = coverage(a, p)
        found = byday[name] = lead.groupby(a.pos).count().reindex(pos, fill_value=0)
        valid = p.dropna(subset="mfe")
        rows.append(
            dict(
                model=name,
                **summary(p),
                meanDaily=len(p) / len(pos),
                discovered=lead.count(),
                recall=100 * lead.count() / len(a),
                events=len(a),
                lead=lead.mean(),
                per100=100 * lead.count() / len(p),
                peakName=100 * p.symbol.value_counts(normalize=True).max(),
                peakGroup=100 * p.sector.value_counts(normalize=True).max(),
                maxHigh=valid.mfe.max(),
                worstLow=valid.mae.min()
            )
        )
        first = p.index.isin(disjoint(p, 20))
        for dim, v in [
            ("phase", np.where(first, "first", "repeat")),
            ("year", p.date.dt.year),
        ]:
            for key, z in p.groupby(v):
                split.append(dict(model=name, kind=dim, bucket=key, **summary(z)))
    emit("systems", rows)
    emit("segments", split)
    saved.to_parquet(CACHE / "choices.parquet")
    stats = []
    for k, b in [
        ("mix5", "D5"),
        ("fill10", "M10"),
        ("fill10", "D10"),
        ("timing", "D5"),
    ]:
        d = byday[k] - byday[b]
        if k == "timing":
            common = leads[k] - leads[b]
            d = common.groupby(a.pos).mean().reindex(pos)
        for block in (10, 20, 30):
            z = paired(d, block)
            z.pop("mde", None)
            stats.append(dict(model=k, ref=b, block=block, **z))
    df = pd.DataFrame(stats)
    use = df.block == 20
    df.loc[use, "holm"] = holm(df.loc[use, "p"])
    emit("paired", df)
    m, d = leads["M5"].notna(), leads["D5"].notna()
    assert (m.sum(), d.sum()) == (410, 1825)
    counts = day.dual.value_counts().sort_index()
    overlap = dict(
        days=len(day),
        dual=int(day.dual.sum()),
        daysWithBoth=int(day.dual.gt(0).sum()),
        distribution={str(k): int(v) for k, v in counts.items()},
        MOnly=int((m & ~d).sum()),
        DOnly=int((d & ~m).sum()),
        shared=int((d & m).sum()),
        union=int((d | m).sum()),
        grossSlots=int(day.M5.sum() + day.D5.sum()),
        jointTiming=int((leads["timing"].notna() & d).sum()),
    )
    (OUT / "overlap.json").write_text(json.dumps(overlap, indent=2))
    # Canonical comparison uses only candidate-dates with reconstructed inputs.
    r = x[x.score.notna()].copy()
    r = r[r.groupby("pos").pos.transform("size") >= 5]
    from research.nf_quant.study import rank

    events = r.loc[r.t7.notna()]
    anchors = (
        events.loc[disjoint(events, 20), ["pos", "symbol", "t7"]]
        .sort_values("pos")
        .reset_index(drop=True)
    )
    anchors["touch"] = anchors.pos + anchors.t7
    sub = []
    for k in ("score", "frozen", "stockOnly", "baseline", "freshMom"):
        p = rank(r, k)
        lead = coverage(anchors, p)
        sub.append(
            dict(
                model=k,
                **summary(p),
                events=len(anchors),
                discovered=lead.count(),
                recall=100 * lead.notna().mean(),
                lead=lead.mean(),
                per100=100 * lead.count() / len(p)
            )
        )
    emit("matched", sub)


if __name__ == "__main__":
    start = time.process_time()
    CACHE.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    x = read(SAVE / "ranked.parquet")
    obs = panel("continuation")
    x = x.merge(
        obs.drop(columns=obs.columns.intersection(x.columns).difference(KEY)),
        on=KEY,
        validate="one_to_one",
    )
    a = read(RUN / "continuation_episodes.parquet")
    evaluate(x, a[a.pos >= x.pos.min()].reset_index(drop=True))
    print(time.process_time() - start)
