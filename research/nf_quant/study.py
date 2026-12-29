"""New tests only. Read frozen SF05.1 features and NF-OSS paths."""

import json, time
from pathlib import Path
import numpy as np
import pandas as pd
from research.nf_oss.evaluate import (
    panel,
    summary,
    ic,
    disjoint,
    select,
    RUN,
    paired,
    holm,
)
from research.nf_oss.paths import SF, KEY, MODELS, read, digest, FILES
from .engine import features, choose

HERE = Path(__file__).parent
SAVE = RUN.parent / "quant1"
REPORT = HERE / "results"
METHODS = MODELS + ["pair", "point", "normalized", "freshMom", "freshPair"]


def emit(name, rows):
    pd.DataFrame(rows).to_csv(
        REPORT / (name + ".csv"), index=False, float_format="%.7g"
    )


def inputs():
    x = panel("continuation")
    f = read(
        SF / "forecasts_continuation/matured.pq",
        KEY + ["pullback", "rs", "sigma", "liquid"],
    )
    x = (
        x.merge(f, on=KEY, validate="one_to_one")
        .sort_values(["pos", "symbol"])
        .reset_index(drop=True)
    )
    assert len(x) == 233641
    return x


def fit(x, dates, end=None):
    # Average within-date squared pair differences equals twice centred
    # squared error under uniform sampling with replacement.
    a = features(x)
    v = x.mfe.notna().values
    df = x.loc[v]
    t = df.groupby("pos")
    y = t.mfe.rank(pct=True).values
    f = pd.DataFrame(a[v], index=df.index)
    fc = (f - f.groupby(df.pos).transform("mean")).values
    one = np.column_stack((np.ones(v.sum()), a[v]))
    out = np.full((len(x), 2), np.nan)
    folds = []
    begin = 0
    stats = [np.zeros((8, 9)), np.zeros((9, 10))]
    weights = 1 / t.mfe.transform("size").to_numpy()
    pos = df.pos.to_numpy()
    for month, g in x[x.date.ge("2022-01-01")].groupby(x.date.dt.to_period("M")):
        if end and str(month) > end:
            break
        first = g.pos.min()
        last = pos.searchsorted(first - 22)
        assert last > 0 and pos[last - 1] + 22 < first
        sl = slice(begin, last)
        beta = []
        for j, (design, target) in enumerate(
            [(fc, y), (one, np.log1p(df.mfe.to_numpy().clip(min=0)))]
        ):
            z = design[sl]
            stats[j] += z.T @ (weights[sl, None] * np.column_stack([z, target[sl]]))
            s = stats[j]
            penalty = np.eye(len(s)) * 0.01 * weights[:last].sum()
            if j == 1:
                penalty = np.eye(len(s)) * 0.01 * s[0, 0]
                penalty[0, 0] = 0
            b = np.linalg.solve(s[:, :-1] + penalty, s[:, -1])
            out[g.index, j] = a[g.index] @ b[-8:] + (b[0] if j else 0)
            beta.append(b.tolist())
        begin = last
        folds.append(
            dict(
                month=str(month),
                fitThrough=str(dates[pos[last - 1] + 20].date()),
                first=str(g.date.min().date()),
                rows=int(last),
                pair=beta[0],
                point=beta[1],
            )
        )
    return out, folds


def rank(x, m):
    col = {"freshMom": "baseline", "freshPair": "pair"}.get(m, m)
    if not m.startswith("fresh"):
        return select(x, col).copy()
    out = []
    last = {}
    for pos, g in x.sort_values(
        ["pos", col, "symbol"], ascending=[True, False, True]
    ).groupby("pos"):
        symbols = choose(g.symbol.tolist(), last, pos, True)
        idx = dict(zip(g.symbol, g.index))
        out.extend(idx[s] for s in symbols)
    return x.loc[out].copy()


def events(anchors, p, pos):
    f = pd.merge_asof(
        anchors.rename(columns={"pos": "anchor"}),
        p[["pos", "symbol"]].sort_values("pos"),
        by="symbol",
        left_on="anchor",
        right_on="pos",
        direction="forward",
    )
    f["lead"] = (f.touch - f.pos).where(f.pos < f.touch)
    counts = f.groupby("anchor").lead.count().reindex(pos, fill_value=0)
    return counts, f.lead.mean(), f.lead.median()


def test(x):
    anchors = read(RUN / "continuation_episodes.parquet")
    anchors = anchors[anchors.pos >= x.pos.min()]
    slots = x.groupby("pos").size().clip(upper=5)
    year = x.groupby("pos").date.min().dt.year
    ranges, recalls, metrics, segments, bands, sub = [], [], [], [], [], []
    scores = x[KEY + ["pos"] + METHODS[:-2]].copy()
    measured = x[x.mfe.notna()].copy()
    measured["gain"] = measured.groupby("pos").mfe.rank(pct=True)
    ideal = select(measured, "gain").copy()

    def dcg(p):
        return (p.gain / np.log2(2 + p.groupby("pos").cumcount())).groupby(p.pos).sum()

    best = dcg(ideal)
    x["gain"] = measured.gain
    for m in METHODS:
        p = rank(x, m)
        assert p.groupby("pos").size().equals(slots) and not p.duplicated(KEY).any()
        p["order"] = p.groupby("pos").cumcount() + 1
        scores[m + "_rank"] = p.order
        v = p[p.mfe.notna()]
        dates = v.groupby("pos").mfe.median().rename(m)
        ranges.append(dates)
        n, lead, medianLead = events(anchors, p, slots.index)
        recalls.append((n * 100 / slots).rename(m))
        first = p.index.isin(disjoint(p, 20))
        full = p.groupby("pos").mfe.count().eq(5)
        ndcg = dcg(p).div(best).where(full).mean()
        col = {"freshMom": "baseline", "freshPair": "pair"}.get(m, m)
        metrics.append(
            dict(
                model=m,
                **summary(p),
                dailyMedian=dates.mean(),
                events=len(anchors),
                discovered=n.sum(),
                per100=100 * n.sum() / len(p),
                recall=100 * n.sum() / len(anchors),
                missed=len(anchors) - n.sum(),
                lead=lead,
                medianLead=medianLead,
                firstN=first.sum(),
                NDCG5=ndcg,
                baseIC=ic(x, col),
                singleName=100 * p.symbol.value_counts(normalize=True).max(),
                topSector=100 * p.sector.value_counts(normalize=True).max(),
                maxHigh=v.mfe.max(),
                worstLow=v.mae.min(),
                clipped=v.mfe.clip(upper=x.mfe.quantile(0.99)).mean(),
                miss=100 * v.t7.isna().mean(),
                falsePositive=100 * v.t7.isna().sum() / x.mfe.lt(7).sum(),
                repeatYesterday=100
                * p.sort_values("pos").groupby("symbol").pos.diff().eq(1).mean()
            )
        )
        for category, key in [
            ("phase", np.where(first, "first", "repeat")),
            ("year", p.date.dt.year),
            ("month", p.date.dt.to_period("M")),
            ("liquid", p.liquid >= np.log(1e8)),
            ("rank", p.order),
            ("rising", p.market > 0),
        ]:
            for name, g in p.groupby(key):
                segments.append(dict(model=m, split=category, group=name, **summary(g)))
        if not m.startswith("fresh"):
            q = x.groupby("pos")[col].rank(pct=True)
            for k, g in x.groupby(pd.cut(q, [0, 0.1, 0.5, 0.9, 1])):
                bands.append(dict(model=m, band=str(k), **summary(g)))
    scores.to_parquet(SAVE / "ranked.parquet", index=False)
    emit("ranking", metrics)
    emit("segments", segments)
    emit("bands", bands)
    daily = pd.concat(ranges, axis=1)
    nov = pd.concat(recalls, axis=1)
    daily.to_csv(SAVE / "daily.csv")
    nov.to_csv(SAVE / "discovery.csv")
    for m in METHODS[5:]:
        a, b = (nov, "stockOnly") if m.startswith("fresh") else (daily, "baseline")
        delta = a[m] - a[b]
        for block in [10, 20, 30]:
            v = paired(delta, block)
            v.pop("mde", None)
            sub.append(
                dict(
                    model=m,
                    ref=b,
                    block=block,
                    yearsUp=delta.groupby(year).mean().gt(0).sum(),
                    **v
                )
            )
    df = pd.DataFrame(sub)
    mask = df.block.eq(20)
    df.loc[mask, "holm"] = holm(df.loc[mask, "p"])
    emit("paired", df)
    z = x[x.score.notna()]
    z = z[z.groupby("pos").pos.transform("size") >= 5]
    emit(
        "canonical", [dict(model=m, **summary(rank(z, m))) for m in METHODS + ["score"]]
    )
    emit("ratings", [dict(rating=k, **summary(g)) for k, g in z.groupby("rating")])
    tight = x.tight <= x.groupby("pos").tight.transform("median")
    groups = [x.groupby("pos").baseline.rank(pct=True).gt(0.5), tight, x.volume >= 1]
    emit(
        "structure",
        [
            dict(upper=k[0], tight=k[1], volume=k[2], **summary(g))
            for k, g in x.groupby(groups)
        ],
    )


def sectors():
    x = panel("sector")
    g = read(SF / "groups.parquet", ["pos", "sector", "momentum", "breadth"])
    ix = g.set_index(["pos", "sector"])

    def at(col, h):
        return (
            ix[col].reindex(pd.MultiIndex.from_arrays([x.pos + h, x.sector])).to_numpy()
        )

    x["delta"] = x.breadth - at("breadth", -3)
    x["next"] = at("momentum", 5)
    x["diff"] = at("breadth", 5) - x.breadth
    x = x.merge(
        read(SF / "sector_labels.parquet", KEY + ["m5"]), on=KEY, validate="one_to_one"
    )
    rows = []
    for leader, v in x[(x.date >= "2022-01-01") & x.delta.notna()].groupby(
        x.momentum > 0.75
    ):
        for m in ["momentum", "breadth", "delta", "expanding"]:
            z = select(v, m, 3)
            rows.append(
                dict(
                    incumbent=leader,
                    model=m,
                    n=len(z),
                    measured=z.next.count(),
                    leadership=100 * z.next.dropna().gt(0.75).mean(),
                    broader=100 * z["diff"].dropna().gt(0).mean(),
                    close5=100 * z.m5.mean(),
                )
            )
    emit("sectors", rows)


if __name__ == "__main__":
    start = time.process_time()
    REPORT.mkdir(exist_ok=True)
    SAVE.mkdir(exist_ok=True)
    x = inputs()
    dates = read(SF / "returns.parquet").index
    file = SAVE / "scores.parquet"
    if not file.exists():
        pred, folds = fit(x, dates)
        (REPORT / "fits.json").write_text(json.dumps(folds))
        x[["pair", "point"]] = pred
        x[KEY + ["pair", "point"]].to_parquet(file, index=False)
    else:
        v = read(file)
        pd.testing.assert_frame_equal(v[KEY], x[KEY])
        x[["pair", "point"]] = v[["pair", "point"]]
    x = x[x.date >= "2022-01-01"].copy()
    assert np.isfinite(x[["pair", "point", "sigma"]]).all().all()
    x["normalized"] = (x.momentum + x.impulse) / x.sigma.clip(lower=0.001)
    test(x)
    sectors()
    (SAVE / "inputs.json").write_text(json.dumps(FILES))
    print("CPU", time.process_time() - start)
