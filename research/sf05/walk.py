"""Incremental, purged monthly forecasts. No realized values enter forecast files."""

import numpy as np
from .sources import *
from .prepare import save, KEY
from research.sf04.run import signature

V = "SF05.1"
BASE = "impulse pullback rs momentum eff sigma speed tight higher volume liquid delivery market participation".split()
EXTRA = "rs3 transition breadth acceleration support gap".split()
SECTOR = "momentum m20 m5 velocity acceleration breadth participation diffusion activity resilience residual market risk5".split()
MODES = ["frozen", "roll126", "roll252", "expanding", "decay", "quarter"]
JOBS = {
    "sector": 5,
    "continuation": 20,
    "shadow": 5,
    "broad": 20,
    "sector3": 3,
    "base10": 10,
}


def dates():
    return pd.DatetimeIndex(pd.read_csv(ROOT / "coverage.csv").date)


def data(k):
    sec = k.startswith("sector")
    fields = SECTOR if sec else BASE + ([] if k == "broad" else EXTRA)
    cols = list(
        dict.fromkeys(
            KEY
            + ["pos", "sector"]
            + fields
            + ([] if sec or k == "broad" else ["continuation", "shadow"])
        )
    )
    name = "groups" if sec else ("broad" if k == "broad" else "dated")
    x = pd.read_parquet(W / (name + ".parquet"), columns=cols)
    if k not in ["broad", "sector", "sector3"]:
        x = x[x["shadow" if k == "shadow" else "continuation"]]
    x = x.sort_values(KEY).reset_index(drop=True)
    if not sec:
        x["interaction"] = x.eff * x.impulse
        fields = fields + ["interaction"]
    return x, fields


def labels(x, k, cols):
    arr = []
    for y in (
        ["sector_labels"]
        if k.startswith("sector")
        else [f"labels{y}" for y in range(x.date.min().year, x.date.max().year + 1)]
    ):
        t = pd.read_parquet(W / (y + ".parquet"), columns=KEY + cols)
        part = x if k.startswith("sector") else x[x.date.dt.year == int(y[-4:])]
        a = part[KEY].merge(
            t, on=KEY, how="left", validate="one_to_one", indicator=True
        )
        assert a._merge.eq("both").all()
        arr.append(a[cols])
    return pd.concat(arr, ignore_index=True)


# Raw sufficient statistics per newly eligible signal day. Standardize on each fit.
# [1, observed masks, observed feature values, targets]. Mask moments give exact
# mean imputation even when delivery is unavailable for entire training vintages.
def fit(m, p):
    mask = slice(1, 1 + p)
    f = slice(1 + p, 1 + 2 * p)
    y = slice(1 + 2 * p, None)
    n = m[0, 0]
    mu = m[0, f] / np.maximum(m[0, mask], 1e-12)
    c = (
        m[f, f]
        - mu[:, None] * m[mask, f]
        - mu * m[f, mask]
        + np.outer(mu, mu) * m[mask, mask]
    )
    sd = np.sqrt(np.maximum(c.diagonal() / n, 1e-12))
    cov = c / np.outer(sd, sd) / n
    rhs = (m[f, y] - mu[:, None] * m[mask, y]) / sd[:, None] / n
    beta = np.linalg.solve(cov + 0.10 * np.eye(p), rhs)
    return mu, sd, m[0, y] / n, beta


def forecast(f, a):
    mu, sd, prior, beta = f
    z = np.where(np.isfinite(a), (a - mu) / sd, 0)
    v = prior + z @ beta
    v[:, 1:] = np.clip(v[:, 1:], 0, 1)
    return v, z * beta[:, 0]


def moments(a, t):
    obs = np.isfinite(a)
    z = np.column_stack([np.ones(len(a)), obs, np.where(obs, a, 0), t])
    return z.T @ z


def valid_labels(y, h, sec):
    v = y["net" + str(h)].values
    hit = y["hit" + str(h)].values
    stop = y["fail" + str(h)].values
    return np.column_stack(
        [
            np.clip(v, -0.30, 0.30),
            v > 0,
            hit > 0,
            (hit > 0) & ((stop == 0) | (hit < stop)),
            stop > 0,
        ]
    )


def simulate(x, fields, y, k, h, calendar, folder):
    # Earlier forecasts are durably checkpointed before later training chunks are read.
    x = x.copy()
    pos = x.pos.to_numpy(int)
    assert (calendar[pos] == x.date).all() and np.all(np.diff(pos) >= 0)
    a = x[fields].to_numpy(float)
    sec = k.startswith("sector")
    jobs = (
        MODES if k in ["continuation", "shadow", "sector"] else ["frozen", "expanding"]
    )
    if k in ["continuation", "shadow"]:
        jobs = jobs + ["stockOnly"]
    start = 0
    stats = {}
    days = []
    models = {}
    records = []
    boundaries = np.r_[
        0,
        np.flatnonzero(
            x.date.dt.to_period("M").values[1:] != x.date.dt.to_period("M").values[:-1]
        )
        + 1,
        len(x),
    ]
    dim = 1 + 2 * len(fields) + 5
    allsum = np.zeros((dim, dim))
    decay = allsum.copy()
    last = pos[0]
    nobs = 0
    for left, right in zip(boundaries, boundaries[1:]):
        cursor = pos[left]
        upper = cursor - h - 2
        # The outcome of signal s is eligible only at session s+h+3.
        end = np.searchsorted(pos, upper)
        if end > start:
            train = valid_labels(y.iloc[start:end], h, sec)
            edges = np.r_[
                start, np.flatnonzero(np.diff(pos[start:end])) + 1 + start, end
            ]
            for lo, hi in zip(edges, edges[1:]):
                target = train[lo - start : hi - start]
                good = np.isfinite(target[:, 0])
                if not good.any():
                    continue
                t = pos[lo]
                days.append(t)
                mat = moments(a[lo:hi][good], target[good])
                stats[t] = mat
                allsum += mat
                decay *= 2 ** (-(t - last) / budget["half_life"])
                decay += mat
                last = t
                nobs += good.sum()
            start = end
        if len(days) < 126:
            continue
        assert last + h + 2 < cursor
        te = x.iloc[left:right]
        fold = te.date.iloc[0].strftime("%Y-%m")
        path = folder / (fold + ".parquet")
        pred = te[KEY + ["pos", "sector"]].copy()
        for m in jobs:
            refresh = m not in models or (
                m != "frozen"
                and (m != "quarter" or te.date.iloc[0].month in (1, 4, 7, 10))
            )
            if refresh:
                use = fields if m != "stockOnly" else BASE + ["interaction"]
                w = int(m[4:]) if m.startswith("roll") else 0
                trainDays = [t for t in days if t >= upper - w] if w else days
                if not trainDays:
                    continue
                mat = (
                    sum((stats[t] for t in trainDays), np.zeros_like(allsum))
                    if w
                    else (decay if m == "decay" else allsum)
                )
                indexes = [fields.index(f) for f in use]
                sub = (
                    [0]
                    + [1 + i for i in indexes]
                    + [1 + len(fields) + i for i in indexes]
                    + list(range(dim - 5, dim))
                )
                model = fit(mat[np.ix_(sub, sub)], len(use))
                info = dict(
                    trainingStart=calendar[trainDays[0]],
                    trainingEnd=calendar[last],
                    maturedThrough=calendar[last + h],
                    updated=calendar[cursor],
                    examples=int(mat[0, 0]) if w else nobs,
                    trainDates=len(trainDays),
                    base=model[2][1],
                )
                models[m] = (model, indexes, info)
            model, indexes, info = models[m]
            v, attr = forecast(model, a[left:right, indexes])
            for i, suffix in enumerate(["", "_prob", "_touch", "_first", "_risk"]):
                pred[m + suffix] = v[:, i].astype("float32")
            j = np.abs(model[-1][:, 0]).argmax()
            records.append(
                dict(
                    version=V,
                    pool=k,
                    fold=fold,
                    h=h,
                    model=m,
                    testStart=te.date.iloc[0],
                    testEnd=te.date.iloc[-1],
                    predictions=len(te),
                    driver=fields[indexes[j]],
                    coefficient=model[-1][j, 0],
                    **info,
                )
            )
            if m == "expanding":
                pred["positive"] = [
                    fields[i] if v > 0 else "none"
                    for i, v in zip(np.array(indexes)[attr.argmax(1)], attr.max(1))
                ]
                pred["negative"] = [
                    fields[i] if v < 0 else "none"
                    for i, v in zip(np.array(indexes)[attr.argmin(1)], attr.min(1))
                ]
        if not path.exists():
            tmp = path.with_suffix(".part")
            pred.to_parquet(tmp, index=False)
            tmp.replace(path)
        for t in list(stats):
            if t < upper - max(budget["windows"]):
                del stats[t]
    return pd.DataFrame(records)


def folder(k):
    return W / ("forecasts_" + k)


def run(k):
    h = JOBS[k]
    d = folder(k)
    d.mkdir(exist_ok=True)
    files = [
        ROOT / "PROTOCOL.md",
        ROOT / "budget.json",
        ROOT / "walk.py",
        W
        / (
            (
                "groups"
                if k.startswith("sector")
                else "broad" if k == "broad" else "dated"
            )
            + ".parquet"
        ),
    ]
    files += (
        [W / "sector_labels.parquet"]
        if k.startswith("sector")
        else sorted(W.glob("labels*.parquet"))
    )
    pin = signature(files)
    lock = d / "signature"
    if lock.exists() and lock.read_text() != pin:
        raise RuntimeError(
            "Preserve predictions. Start a new version for changed inputs."
        )
    lock.write_text(pin)
    if (d / "fits.csv").exists():
        return
    x, fields = data(k)
    y = labels(x, k, [f + str(h) for f in ("net", "hit", "fail")])
    t = time.monotonic()
    fits = simulate(x, fields, y, k, h, dates(), d)
    fits.to_csv(d / "fits.csv", index=False)
    print(k, len(x), len(fits), round(time.monotonic() - t, 2), flush=True)


if __name__ == "__main__":
    for k in sys.argv[1:] or JOBS:
        run(k)
