"""Build historical research cards from saved forecasts. Final fit never enters the replay."""

from .economics import *
from scipy.spatial import cKDTree

WEB = ROOT / "web"


def clean(x):
    if isinstance(x, (np.floating, float)):
        return round(float(x), 5) if np.isfinite(x) else None
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (pd.Timestamp, np.datetime64)):
        return str(x)[:10]
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [clean(v) for v in x]
    return x


def dump(k, a):
    (WEB / (k + ".json")).write_text(
        json.dumps(clean(a), default=str, allow_nan=False, separators=(",", ":")),
        encoding="utf8",
    )


def analogues(past, current, fields, h):
    # Historical descriptive examples, never a model feature.
    ref = past[past.y.notna()].copy()
    a = ref[fields].to_numpy(float)
    v = current[fields].to_numpy(float)
    sd = np.maximum(np.nan_to_num(np.nanstd(a, axis=0)), 1e-6)
    with np.errstate(invalid="ignore"):
        center = np.nansum(a, axis=0) / np.maximum(1, np.isfinite(a).sum(0))

    def norm(q):
        return np.nan_to_num((q - center) / sd).clip(-4, 4)

    dist, ids = cKDTree(norm(a)).query(norm(v), k=min(len(ref), 36))
    out = []
    for ds, indices in zip(dist, ids):
        cases = []
        seen = set()
        for r, i in zip(ds, indices):
            k = ref.iloc[i]
            if k.date in seen:
                continue
            seen.add(k.date)
            cases.append([k.symbol, k.date, k.y, r / np.sqrt(len(fields))])
            if len(cases) == 8:
                break
        out.append(cases)
    return out


def final(k):
    h = JOBS[k]
    calendar = dates()
    d, fields = data(k)
    a = d[d.pos < len(calendar) - h - 3].copy()
    a["y"] = labels(a, k, ["net" + str(h)]).iloc[:, 0].values
    a = a[a.y.notna()]
    target = valid_labels(
        labels(a, k, [j + str(h) for j in ("net", "hit", "fail")]), h, k == "sector"
    )
    m = fit(moments(a[fields].to_numpy(float), target), len(fields))
    last = d[d.pos == len(calendar) - 1].copy()
    assert len(last) > 0
    pred, con = forecast(m, last[fields].to_numpy(float))
    last["rankScore"] = pred[:, 0]
    last["positive"] = [
        fields[i] if v > 0 else "none" for i, v in zip(con.argmax(1), con.max(1))
    ]
    last["negative"] = [
        fields[i] if v < 0 else "none" for i, v in zip(con.argmin(1), con.min(1))
    ]
    last = last.sort_values("rankScore", ascending=False).head(
        16 if k == "sector" else 10
    )
    examples = analogues(a, last, fields, h)
    np.savez(
        W / ("refit_" + k + ".npz"),
        fields=fields,
        mean=m[0],
        sd=m[1],
        prior=m[2],
        weights=m[3],
    )
    records = []
    for (_, r), cases in zip(last.iterrows(), examples):
        wins = [c for c in cases if c[2] > 0]
        loss = [c for c in cases if c[2] <= 0]
        records.append(
            dict(
                pool=k,
                date=r.date,
                h=h,
                sector=r.sector,
                symbol=r.symbol,
                estimate=r.rankScore,
                positive=r.positive,
                positiveValue=r.get(r.positive),
                negative=r.negative,
                negativeValue=r.get(r.negative),
                support=len(wins),
                analogues=len(cases),
                win=wins[0][:3] if wins else None,
                loss=loss[0][:3] if loss else None,
                trainingEnd=a.date.max(),
                matured=calendar[a.pos.max() + h],
                rows=len(a),
            )
        )
    return records


def replay(k):
    h = JOBS[k]
    f = folder(k)
    x = pd.read_parquet(f / "matured.pq")
    x = x[x.momentum <= 0.75] if k == "sector" else x
    top = x.merge(pd.read_parquet(f / "expanding.picks"), on=KEY).sort_values(KEY)
    # Supplied outputs only. Attach additional mature price paths to the same forecasts.
    y = labels(top, k, [f"net{v}" for v in [3, 5, 10, 20]])
    top = top.copy()
    for v in y:
        top[v] = y[v].values
    top = top.sort_values(
        ["date", "expanding", "symbol"], ascending=[True, False, True]
    )
    fields = (
        ["momentum", "velocity", "breadth", "acceleration"]
        if k == "sector"
        else ["rs", "sigma", "eff", "volume", "impulse", "transition"]
    )
    fits = pd.read_csv(f / "fits.csv")
    fitdates = fits[fits.model == "expanding"].set_index("fold")
    indexed = {}
    for month, t in top.groupby("fold"):
        cutoff = fitdates.loc[month, "trainingEnd"]
        first = t.groupby("date").head(1)
        prev = x[x.date <= cutoff]
        assert prev.maturity.max() < t.date.min() if len(prev) else True
        if len(prev) < 36:
            # The first test block only has training history in the source panel.
            a, _ = data(k)
            prev = a[a.date <= cutoff].copy()
            prev["y"] = labels(prev, k, ["net" + str(h)]).values.ravel()
        else:
            prev = prev.tail(5000)
        examples = analogues(prev, first, fields, h)
        for (day, group), cases in zip(t.groupby("date"), examples):
            r = group.iloc[0]
            indexed[str(day.date())] = dict(
                cut=cutoff,
                regime=r.regime,
                market=r.market,
                examples=[c[:3] for c in cases[:2]],
                items=group[
                    [
                        "symbol",
                        "sector",
                        "expanding",
                        "positive",
                        "negative",
                        "net3",
                        "net5",
                        "net10",
                        "net20",
                    ]
                ].values.tolist(),
            )
    for year in sorted(set(s[:4] for s in indexed)):
        dump(k + year, {s: v for s, v in indexed.items() if s[:4] == year})
    return list(indexed)


def run():
    WEB.mkdir(exist_ok=True)
    ranks = []
    days = {}
    for k in ["sector", "continuation", "shadow"]:
        ranks += final(k)
        days[k] = replay(k)
        print(k, len(days[k]), flush=True)
    save("latest", pd.DataFrame(clean(ranks)))
    models = pd.read_csv(ROOT / "performance.csv")
    folds = pd.read_csv(ROOT / "folds.csv")
    curves = []
    for k in JOBS:
        df = pd.read_csv(folder(k) / "curves.csv")
        for m, q in df.groupby("model"):
            r = q.groupby(q.date.str[:7]).agg(
                date=("date", "last"), equity=("equity", "last"), dd=("dd", "min")
            )
            curves.append(dict(pool=k, model=m, points=r.values.tolist()))
    seg = pd.read_csv(ROOT / "segments.csv")
    dump(
        "summary",
        dict(
            ranks=ranks,
            days=days,
            models=models.to_dict("records"),
            segments=seg.to_dict("records"),
            curves=curves,
            folds=folds[
                [
                    "pool",
                    "model",
                    "fold",
                    "trainingStart",
                    "trainingEnd",
                    "updated",
                    "examples",
                    "n",
                    "accuracy",
                    "brier",
                    "net",
                    "portfolio",
                    "drawdown",
                    "negative",
                    "hitLoss",
                    "driver",
                ]
            ].values.tolist(),
        ),
    )


if __name__ == "__main__":
    run()
