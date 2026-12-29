"""Exercise the release engine on real observations, independently of the web snapshot."""

import json
import numpy as np
import pandas as pd
from .study import inputs, SAVE, REPORT, SF, read, KEY, fit
from .daily import generate, public, updates, encode


def replay():
    x = inputs()
    dates = read(SF / "returns.parquet").index
    # Information cutoff test. Change even post-fit outcomes, including a signal
    # 22 sessions earlier, and require the January predictions to remain identical.
    saved = read(SAVE / "scores.parquet")
    jan = x.date.between("2022-01-01", "2022-01-31")
    altered = x.copy()
    altered.loc[x.pos >= x.loc[jan, "pos"].min() - 22, "mfe"] = 999
    preds, _ = fit(altered, dates, "2022-01")
    np.testing.assert_allclose(
        preds[jan], saved.loc[jan, ["pair", "point"]], atol=1e-11
    )
    days = x.date.unique()[-70:]
    bars = read(
        SF / "raw2026.parquet", KEY + ["close", "high", "low", "factor", "breaks"]
    )
    raw = bars.set_index(KEY)
    expected = read(SAVE / "ranked.parquet")
    expected = expected[expected.baseline_rank.notna()].set_index(KEY)
    eligible = read(SF / "obs2026.parquet", KEY + ["sector", "fast", "mom"])
    truths = x.set_index(KEY)
    log = []
    checks = 0
    for day in days:
        q = x[x.date == day].set_index("symbol")
        u = eligible[eligible.date.eq(day)].set_index("symbol")
        u = u.loc[u.sector.notna()].copy()
        u["status"] = "Eligible"
        u["classification"] = u.sector
        u["above"] = u.fast
        u["trend"] = u.mom
        earlier = eligible[eligible.date.eq(dates[dates.get_loc(day) - 3])].set_index(
            "symbol"
        )
        u["priorAbove"] = earlier.fast
        u["priorTrend"] = earlier.mom
        u["close"] = raw.loc[day].close
        u["momentum"] = q.momentum
        u["volumeX"] = q.volume
        u["impulse"] = q.impulse
        u["pullback"] = q.pullback
        # Board proxy for the QA run is limited to groups with observed peers.
        u["momentum"] = u.momentum.fillna(u.mom)
        today = raw.loc[day]
        yesterday = raw.loc[dates[dates.get_loc(day) - 1]]
        a = today.join(yesterday.close.rename("prev"))
        a = a.loc[(a.factor == 1) & ~a.breaks]
        completed = dict(
            zip(a.index, a[["high", "low", "close", "prev"]].to_numpy().tolist())
        )
        b = generate(
            str(pd.Timestamp(day).date()),
            u.astype(
                {
                    k: float
                    for k in ["momentum", "impulse", "pullback", "volumeX", "close"]
                }
            ),
            log[-60:],
            completed,
        )
        assert [r["symbol"] for r in b["picks"][:5]] == expected.loc[day].sort_values(
            "baseline_rank"
        ).index.tolist()
        for signal in b["picks"]:
            assert np.isclose(signal["price"], q.loc[signal["symbol"], "reference"])
        if len(log) >= 20:
            for signal in log[-20]["picks"]:
                z = b["active"][signal["key"]]
                truth = truths.loc[(pd.Timestamp(signal["day"]), signal["symbol"])]
                if not z.get("broken") and np.isfinite(truth.mfe):
                    np.testing.assert_allclose(
                        [z["high"], z["low"], z["end"]],
                        [truth.mfe, truth.mae, truth.end],
                        atol=0.0001,
                    )
                    checks += 1
        log.append(b)
    assert checks >= 300
    f = public(log[-1], log[-61:-1])
    report = dict(
        days=len(log),
        start=log[0]["day"],
        last=log[-1]["day"],
        n=checks,
        summary=f["monitoring"],
        replayBytes=len(encode(f)),
        picks=sum(len(b["picks"]) for b in log),
    )
    (REPORT / "qa.json").write_bytes(encode(report))
    print(report)


if __name__ == "__main__":
    replay()
