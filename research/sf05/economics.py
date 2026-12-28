"""Same signal-date candidates, same capital, no access to fill outcomes when sizing."""

from .walk import *
from research.sf03.stats import paired, holm
from collections import Counter
import gc


def predictions(k):
    files = sorted(folder(k).glob("*.parquet"))
    return pd.concat([pd.read_parquet(p) for p in files], ignore_index=True)


def book(chosen, h, cap, calendar, end, sec):
    # Independent capital per sleeve rotates every h sessions. No duplicate live symbols.
    start = int(chosen.pos.min())
    count = end - start + 1
    wealth = np.ones(h) / h
    path = np.zeros((count, 3))
    exposure = np.zeros(count)
    names = {}
    groups = Counter()
    opens = {}
    accepted = []
    crowd = []
    notional = np.repeat(wealth[:, None], 3, axis=1)
    costs = np.zeros(3) if sec else np.array([0.003, 0.006, 0.01])
    xs = chosen.pos.values
    sym = chosen.symbol.values
    grp = chosen.sector.values
    marks = chosen[[f"m{i}" for i in range(1, h + 1)]].to_numpy(dtype=float)
    # Unknown paths freeze at last observable mark until scheduled exit. No new picks replace them.
    marks = pd.DataFrame(marks).ffill(axis=1).fillna(0).values
    index = {int(pos): rows for pos, rows in chosen.groupby("pos").indices.items()}
    held = np.zeros((h, 3))
    for i in range(count):
        pos = start + i
        for age in range(1, h + 1):
            prev = pos - age
            if prev not in opens:
                continue
            slot = (prev - start) % h
            picks = opens[prev]
            held[slot] = (
                notional[slot]
                * (
                    marks[picks, age - 1].sum()
                    - len(picks) * costs * (1 if age == h else 0.5)
                )
                / cap
            )
        path[i] = (notional + held).sum(0)
        exposure[i] = len(names)
        crowd.append(max(groups.values(), default=0) / (h * cap))
        for j in opens.pop(pos - h, []):
            names.pop(sym[j])
            if grp[j]:
                groups[grp[j]] -= 1
        slot = i % h
        notional[slot] += held[slot]
        held[slot] = 0
        for j in index.get(pos, []):
            group = grp[j]
            if sym[j] in names or (
                group and not sec and groups[group] >= max(1, int(h * cap * 0.25))
            ):
                continue
            opens.setdefault(pos, []).append(j)
            accepted.append(j)
            names[sym[j]] = 1
            if group:
                groups[group] += 1
    daily = pd.DataFrame(
        dict(
            date=calendar[start : end + 1],
            equity=path[:, 1],
            concurrent=exposure,
            sectorSlots=crowd,
        )
    )
    daily["dd"] = daily.equity / daily.equity.cummax() - 1
    daily["dayret"] = daily.equity.pct_change().fillna(0)
    r = daily.dayret
    ratio = lambda x: r.mean() / x * np.sqrt(252) if x > 0 else np.nan
    return (
        daily,
        dict(
            portfolio=path[-1, 1] - 1,
            cost30=path[-1, 0] - 1,
            cost100=path[-1, 2] - 1,
            maxDD=daily.dd.min(),
            sharpe=ratio(r.std()),
            sortino=ratio(np.sqrt(np.mean(r.clip(upper=0) ** 2))),
            trades=len(accepted),
            utilization=exposure.mean() / (h * cap),
            maxPositions=max(exposure),
            maxSectorSlots=max(crowd),
        ),
        np.array(accepted, int),
    )


def diagnostics(d, m, h):
    # A predicted positive return means the return forecast exceeds zero. Probabilities evaluated separately.
    gross = d.y + (0.006 if "impulse" in d else 0)
    flags = {
        "wrong": (d[m] > 0) != (d.y > 0),
        "roundtrip": (d.hit > 0) & (d.y <= 0),
        "adverse": d.mae <= -0.05,
        "priceGap": d.gapOpen > 0.02,
        "overconfident": (d[m + "_prob"] > 0.60) & (d.y <= 0),
        "costSensitive": gross.between(0.003, 0.010) & ("impulse" in d),
        "weakGroup": d.market < 0,
        "loss": d.y <= 0,
    }
    code = sum(f.astype(int) * (2**i) for i, f in enumerate(flags.values()))
    return code.where(d.y.notna(), -1).astype("int16")


def scores(z, m):
    a = z.loc[
        z.y.notna(),
        [
            "y",
            m,
            m + "_prob",
            "base",
            "hit",
            "fail",
            "firstHit",
            m + "_touch",
            m + "_first",
            m + "_risk",
        ],
    ]
    if a.empty:
        return {}
    y = a.y > 0
    signal = a[m] > 0
    div = lambda u, v: u / v if v else np.nan
    prob = a[m + "_prob"]
    return dict(
        accuracy=(y == signal).mean(),
        precision=div((y & signal).sum(), signal.sum()),
        recall=div((y & signal).sum(), y.sum()),
        falsePositive=div((~y & signal).sum(), (~y).sum()),
        brier=((prob - y.astype(float)) ** 2).mean(),
        bias=prob.mean() - y.mean(),
        baseBrier=((a.base - y.astype(float)) ** 2).mean(),
        maeForecast=(a[m] - a.y).abs().mean(),
        touchBrier=((a[m + "_touch"] - a.hit.gt(0).astype(float)) ** 2).mean(),
        riskBrier=((a[m + "_risk"] - a.fail.gt(0).astype(float)) ** 2).mean(),
        firstBrier=((a[m + "_first"] - a.firstHit.astype(float)) ** 2).mean(),
    )


def summary(t, cap):
    d = t[t.y.notna()]
    p = d.y
    up = p[p > 0]
    dn = p[p < 0]
    return dict(
        signals=len(t),
        fills=len(d),
        mean=p.mean(),
        median=p.median(),
        win=(p > 0).mean(),
        winner=up.mean(),
        loser=dn.mean(),
        profitFactor=up.sum() / -dn.sum() if len(dn) else np.nan,
        hit7=(d.hit > 0).mean(),
        targetFirst=d.firstHit.mean(),
        time7=d.hit[d.hit > 0].mean(),
        mfe=d.mfe.mean(),
        mae=d.mae.mean(),
        slots=t.y.sum() / (cap * t.date.nunique()),
        versusPool=d.relative.mean(),
        outperform=(d.relative > 0).mean(),
    )


def rankic(d, m):
    a = d.loc[d.y.notna(), ["y", "date", m]]
    r = a.groupby("date")[[m, "y"]].rank()
    centered = r - r.groupby(a.date).transform("mean")
    sq = (centered**2).groupby(a.date).sum()
    return (centered[m] * centered.y).groupby(a.date).sum() / np.sqrt(
        sq[m] * sq.y
    ).replace(0, np.nan)


def run(k):
    h = JOBS[k]
    sec = k.startswith("sector")
    calendar = dates()
    cap = 3 if sec else 5
    f = folder(k)
    if (f / "performance.csv").exists():
        return
    x, fields = data(k)
    p = predictions(k)
    fits = pd.read_csv(f / "fits.csv")
    keys = ["date", "symbol", "pos", "sector"]
    x = x.merge(p, on=keys, validate="one_to_one")
    x = x[x.pos + h < len(calendar)].copy().reset_index(drop=True)
    y = labels(
        x,
        k,
        ["gapOpen"]
        + [j + str(h) for j in ("net", "mfe", "mae", "hit", "fail")]
        + [f"m{i}" for i in range(1, h + 1)],
    )
    y = y.rename(
        columns={
            c + str(h): ("y" if c == "net" else c)
            for c in ["net", "mfe", "mae", "hit", "fail"]
        }
    )
    if sec:
        x = x.rename(columns={"m5": "past5", "m20": "past20"})
    x = pd.concat([x, y], axis=1)
    del y, p
    x["entry"] = calendar[x.pos + 1]
    x["maturity"] = calendar[x.pos + h]
    x["learnAfter"] = calendar[(x.pos + h + 3).clip(upper=len(calendar) - 1)].where(
        x.pos + h + 3 < len(calendar)
    )
    x["firstHit"] = (x.hit > 0) & ((x.fail == 0) | (x.hit < x.fail))
    x["relative"] = x.y - x.groupby("date").y.transform("mean")
    x["fold"] = x.date.dt.strftime("%Y-%m")
    x["regime"] = np.where(x.market > 0, "rising", "other")
    x["sector"] = x.sector.fillna("") if k != "broad" else ""
    x["baseline"] = x.momentum
    methods = fits.model.unique().tolist()
    for m in methods:
        x["error_" + m] = diagnostics(x, m, h)
    x.to_parquet(f / "matured.pq", index=False)
    if sec:
        # Evaluate both new leaders and the primary non-leader pool.
        sg = pd.read_parquet(W / "groups.parquet")
        sr = sg.set_index(["pos", "sector"])
        j = pd.MultiIndex.from_arrays([x.pos + h, x.sector])
        x["leaderAfter"] = sr.momentum.reindex(j).values
        x["breadthAfter"] = sr.breadth.reindex(j).values
        x["futureAccel"] = sr.acceleration.reindex(j).values
        x["incumbent"] = x.momentum > 0.75
        x["tier"] = x.groupby("date")["expanding"].rank(pct=True)
        x["tier"] = pd.cut(
            x.tier, [0, 0.25, 0.75, 1], labels=["bottom", "middle", "top"]
        )
        s = x.dropna(subset=["leaderAfter"]).copy()
        s["futureLeader"] = s.leaderAfter > 0.75
        s["broaden"] = s.breadthAfter > s.breadth
        s["fall"] = s.leaderAfter < s.momentum
        s["accelerate"] = s.futureAccel > s.acceleration
        s.groupby(["incumbent", "tier"], observed=True).agg(
            n=("y", "size"),
            net=("y", "mean"),
            relative=("relative", "mean"),
            leader=("futureLeader", "mean"),
            fall=("fall", "mean"),
            breadth=("broaden", "mean"),
            acceleration=("accelerate", "mean"),
        ).to_csv(f / "leadership.csv")
        x = x[x.momentum <= 0.75].copy()
    curves = []
    rows = []
    daily = []
    folds = []
    cal = []
    segments = []
    for m in methods + ["baseline"]:
        info = dict(pool=k, model=m, h=h)
        z = x[["pos", m, "symbol"]].sort_values(
            ["pos", m, "symbol"], ascending=[True, False, True]
        )
        top = (
            x.loc[z.groupby("pos", sort=False).head(cap).index]
            .copy()
            .reset_index(drop=True)
        )
        perf, metrics, idx = book(top, h, cap, calendar, int(x.pos.max()) + h, sec)
        top["accepted"] = False
        top.loc[idx, "accepted"] = True
        top[KEY + ["accepted"]].to_parquet(f / (m + ".picks"), index=False)
        curves.append(perf.assign(**info))
        ic = rankic(x, m)
        avg = top.groupby("date").y.sum() / cap
        daily.append(avg.rename(m))
        acc = {}
        if m != "baseline":
            x["base"] = x.fold.map(fits[fits.model == m].set_index("fold").base)
            acc = scores(x, m)
            a = x.loc[x.y.notna(), ["y", m + "_prob"]]
            for bin, grp in a.groupby(np.floor(a[m + "_prob"] * 10).clip(upper=9)):
                cal.append(
                    dict(
                        **info,
                        bin=bin,
                        n=len(grp),
                        score=grp[m + "_prob"].mean(),
                        rate=(grp.y > 0).mean(),
                    )
                )
        mid = len(avg) // 2
        rows.append(
            dict(
                **info,
                **summary(top, cap),
                **acc,
                **metrics,
                ic=ic.mean(),
                early=avg.iloc[:mid].mean(),
                late=avg.iloc[mid:].mean(),
                start=x.date.min(),
                end=x.date.max(),
                dates=len(avg),
                coverage=len(top) / (cap * len(avg)),
                **paired(avg),
            )
        )
        bymonth = perf.groupby(perf.date.dt.strftime("%Y-%m"))
        tf = top.groupby("fold")
        for month, chunk in x.groupby("fold"):
            t = tf.get_group(month)
            a = bymonth.get_group(month)
            seq = np.r_[1.0, np.cumprod(1 + a.dayret)]
            folds.append(
                dict(
                    **info,
                    fold=month,
                    n=len(chunk),
                    fromDate=chunk.date.min(),
                    through=chunk.date.max(),
                    net=t.y.sum() / (cap * t.date.nunique()),
                    portfolio=seq[-1] - 1,
                    drawdown=(seq / np.maximum.accumulate(seq) - 1).min(),
                    hitLoss=((t.hit > 0) & (t.y <= 0)).sum(),
                    negative=(t.y <= 0).sum(),
                    **(scores(chunk, m) if m != "baseline" else {}),
                )
            )
        for attr in ["regime"] + (["sector"] if k != "broad" else []):
            for name, g in top.groupby(attr):
                segments.append(
                    dict(
                        **info,
                        dimension=attr,
                        group=name,
                        n=len(g),
                        mean=g.y.mean(),
                        win=(g.y > 0).mean(),
                        mae=g.mae.mean(),
                    )
                )
        if k == "continuation":
            for name, g in top.groupby(
                pd.cut(
                    top.impulse, [0.049, 0.10, 0.15, 0.20, 0.30, np.inf], right=False
                ),
                observed=True,
            ):
                segments.append(
                    dict(
                        **info,
                        dimension="impulse",
                        group=str(name),
                        n=len(g),
                        mean=g.y.mean(),
                        win=(g.y > 0).mean(),
                        mae=g.mae.mean(),
                    )
                )
        del z, top
    for name, df in [
        ("curves", pd.concat(curves)),
        ("daily", pd.concat(daily, axis=1).reset_index()),
        ("calibration", pd.DataFrame(cal)),
        ("segments", pd.DataFrame(segments)),
        (
            "folds",
            pd.DataFrame(folds).merge(
                fits, on=["pool", "fold", "model", "h"], how="left"
            ),
        ),
        ("performance", pd.DataFrame(rows)),
    ]:
        df.to_csv(f / (name + ".csv"), index=False, float_format="%.8g")
    print("evaluated", k, len(x), flush=True)


def collect():
    for name in ["performance", "folds", "calibration", "segments"]:
        save(name, pd.concat([pd.read_csv(folder(k) / (name + ".csv")) for k in JOBS]))
    results = []
    for k in JOBS:
        scores = pd.read_csv(folder(k) / "daily.csv")
        for m in scores.columns[1:]:
            if m == "frozen":
                continue
            d = scores[m] - scores.frozen
            for length in ([10, 20, 30] if m == "decay" else [20]):
                results.append(
                    dict(
                        pool=k,
                        model=m,
                        block=length,
                        first=d.iloc[: len(d) // 2].mean(),
                        second=d.iloc[len(d) // 2 :].mean(),
                        **paired(d, length),
                    )
                )
    r = pd.DataFrame(results)
    ix = (r.model == "decay") & (r.block == 20)
    assert ix.sum() == 3
    r.loc[ix, "holm"] = holm(r.loc[ix, "p"])
    save("contrasts", r)


if __name__ == "__main__":
    for job in sys.argv[1:] or JOBS:
        run(job)
        gc.collect()
    if not sys.argv[1:]:
        collect()
