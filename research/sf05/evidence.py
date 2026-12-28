"""Audit forecast records, historical benchmarks and conditional errors. No refit."""

from .economics import *
from research.sf02.sources import digest


def run():
    cal = dates()
    rows = []
    errors = []
    timing = []
    bits = [
        "wrong direction",
        "round trip",
        "5% adverse",
        "gap >2%",
        "overconfidence",
        "cost sensitive",
        "weak market",
        "loss",
    ]
    pred = pd.read_parquet(
        CACHE / "sf04/predictions.parquet", columns=KEY[:1] + ["id", "pool", "estimate"]
    )
    for k in ["sector", "shadow", "continuation"]:
        f = folder(k)
        x = pd.read_parquet(f / "matured.pq")
        sec = k == "sector"
        cap = 3 if sec else 5
        h = JOBS[k]
        if sec:
            x = x[x.momentum <= 0.75].copy()
        for m in ["frozen", "decay", "expanding"]:
            a = x.merge(pd.read_parquet(f / (m + ".picks")), on=KEY)
            a = a[a.y.notna()]
            for j, desc in enumerate(bits):
                errors.append(
                    dict(
                        pool=k,
                        model=m,
                        error=desc,
                        n=len(a),
                        count=((a["error_" + m] & (1 << j)) != 0).sum(),
                    )
                )
            if not sec:
                a["context"] = np.select(
                    [a.transition < 0.4, a.transition > 0.6],
                    ["weak", "strong"],
                    "mixed",
                )
                a["impulseGroup"] = pd.cut(
                    a.impulse,
                    [-np.inf, 0.05, 0.1, 0.15, 0.20, 0.3, np.inf],
                    right=False,
                )
                a["setup"] = (
                    np.where(a.tight < a.sigma * 2, "tight", "other")
                    if k == "continuation"
                    else np.select(
                        [(a.rs3 > 0) & (a.volume > 1), (a.momentum < 0) & (a.rs3 <= 0)],
                        ["activating", "weak"],
                        "other",
                    )
                )
                for field in ["context", "setup", "impulseGroup"]:
                    for name, b in a.groupby(field, observed=True):
                        timing.append(
                            dict(
                                pool=k,
                                model=m,
                                field=field,
                                group=str(name),
                                n=len(b),
                                payoff=b.y.mean(),
                                delivery=b.delivery.mean(),
                                vol=b.volume.mean(),
                                eff=b.eff.mean(),
                                spread=b.rs3.mean(),
                                tight=b.tight.mean(),
                            )
                        )
        z = pred[pred.pool == k].copy()
        z["symbol"] = z.id.str[9:]
        x = x.merge(z[KEY + ["estimate"]], on=KEY, validate="one_to_one")
        if sec:
            old = pd.read_parquet(
                CACHE / "sf04/sectors.parquet",
                columns=["date", "sector", "emerging", "momentum"],
            ).rename(
                columns={
                    "sector": "symbol",
                    "emerging": "sf03",
                    "momentum": "originalMom",
                }
            )
            x = x.merge(old, on=KEY)
            oldModels = ["sf03", "originalMom"]
        else:
            oldModels = ["A", "SF02", "sf03"] + (
                ["omit_compression"] if k == "continuation" else []
            )
            old = pd.read_parquet(
                CACHE / "sf03" / (k + ".parquet"), columns=KEY + oldModels
            )
            x = x.merge(old, on=KEY)
        models = (
            ["baseline", "estimate", "frozen", "expanding", "decay"]
            + oldModels
            + ([] if sec else ["stockOnly"])
        )
        x = x.dropna(subset=models)
        base = None
        for m in ["expanding"] + [v for v in models if v != "expanding"]:
            t = (
                x.sort_values(["pos", m, "symbol"], ascending=[True, False, True])
                .groupby("pos")
                .head(cap)
                .reset_index(drop=True)
            )
            curve, stats, idx = book(t, h, cap, cal, int(x.pos.max()) + h, sec)
            avg = t.groupby("date").y.sum() / cap
            if base is None:
                base = avg
            rows.append(
                dict(
                    pool=k,
                    model=m,
                    candidates=len(x),
                    dates=len(avg),
                    start=x.date.min(),
                    end=x.date.max(),
                    **summary(t, cap),
                    **stats,
                    **paired(avg - base)
                )
            )
        print(k, len(x), flush=True)
    save("common", pd.DataFrame(rows))
    save("errors", pd.DataFrame(errors))
    save("slices", pd.DataFrame(timing))


def audit():
    coverage = pd.read_csv(ROOT / "coverage.csv")
    rows = []
    for y in range(2010, 2027):
        for action in [True, False]:
            from .sources import source

            f, url = source(y, action)
            rows.append(dict(file=f.name, sha256=digest(f), url=url))
    save("manifest", pd.DataFrame(rows))
    print(coverage[["bars", "delivery", "identified", "applied", "turnover"]].sum())


if __name__ == "__main__":
    run()
    audit()
