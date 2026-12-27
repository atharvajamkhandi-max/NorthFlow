import numpy as np
import pandas as pd
import pytest
from .stats import WORK, OUT, END, FENCE, paired, holm
from .panels import mine
from .trades import barrier, sleeve, select
from .stocks import HORIZONS


def test_prefix_and_horizon():
    idx = pd.bdate_range("2024-01-01", periods=160)
    r = pd.DataFrame(
        np.random.default_rng(128).normal(0, 0.01, (160, 6)),
        index=idx,
        columns=list("ABCDEF"),
    )
    a = mine(r.iloc[:130])
    b = mine(r)
    fields = [
        "emerging",
        "momentum",
        "velocity",
        "acceleration",
        "durable",
        "transition",
        "residual",
        "kalman",
        "change",
    ]
    pd.testing.assert_frame_equal(a[fields], b.iloc[: len(a)][fields])
    row = b[(b.date == idx[120]) & (b.sector == "A")].iloc[0]
    assert np.isclose(row.f5, (1 + r.A.iloc[121:126]).prod() - 1)
    assert np.isclose(
        row.futureRank,
        b.loc[(b.date == idx[125]) & (b.sector == "A"), "momentum"].iat[0],
    )


def test_paired_corrected():
    v = pd.Series([0.02, 0.1, 0.002, 0.03])
    np.testing.assert_allclose(holm(v), [0.06, 0.1, 0.008, 0.06])
    a = pd.Series(np.random.default_rng(12).normal(size=120))
    assert paired(a) == paired(a)
    assert paired(a)["low"] < a.mean() < paired(a)["high"]
    assert "p" not in paired(a[:30])


def test_conservative_barriers():
    x = np.array([[0.1, 0.08], [0.02, 0.11], [0.01, 0.02]])
    y = np.array([[-0.06, 0], [-0.07, -0.02], [0, 0]])
    z = np.array([[0, 0], [-0.06, 0], [0, 0]])
    win, tie, pay = barrier(x, y, z, np.array([0.0, 0.0, 0.01]), 0.07, 0.05)
    assert tie.tolist() == [True, False, False] and not win.any()
    np.testing.assert_allclose(pay, [-0.05, -0.06, 0.01])


def test_cash_and_drawdown():
    d = pd.DataFrame(
        dict(pos=[1] * 5, mark1=[-0.1] * 5, mark2=[0.0] * 5, net=[-0.006] * 5)
    )
    m = sleeve(d, 2)
    assert np.isclose(m["portfolio"], -0.003) and np.isclose(m["maxDD"], -0.0515)
    d["net"] = np.nan
    assert sleeve(d, 2)["portfolio"] == 0
    f = pd.DataFrame(
        dict(date=[1, 1], symbol=["B", "A"], score=[0.5, 0.8], net=[0.03, np.nan])
    )
    assert select(f, "score", 1).symbol.tolist() == ["A"]


def test_fixed_design():
    p = pd.read_csv(OUT / "primary.csv")
    x = p[p.holm.notna()]
    assert len(x) == 4 and set(x.strategy) == set(HORIZONS) | {"sector"}
    assert (x.block == 20).all() and (x.period == "all").all()
    assert np.allclose(holm(x.p), x.holm)
    assert len(pd.read_csv(OUT / "audit77.csv")) == 77
    assert len(pd.read_csv(OUT / "fund_checks.csv")) == 30


def test_replay_inputs():
    if not (WORK / "paths.parquet").exists():
        pytest.skip("private cache absent")
    a = pd.read_parquet(WORK / "paths.parquet")
    assert a.date.max() == END and not a.duplicated(["date", "symbol"]).any()
    b = pd.read_parquet(WORK / "bars.parquet")
    assert b.index[a.pos.max() + 20] < FENCE
    z = pd.read_parquet(
        WORK / "enriched.parquet",
        columns=["date", "symbol", "exit5", "exit10", "exit20"],
    )
    y = a.merge(z, on=["date", "symbol"], validate="one_to_one")
    for n in [5, 10, 20]:
        np.testing.assert_allclose(
            y["net" + str(n)], y["exit" + str(n)] - 0.006, equal_nan=True, atol=1e-9
        )
    from .radar import payload

    d = payload()
    assert d["dates"][-1] == "2026-09-30"
    assert not any(
        "exit" in field or "peak" in field
        for rows in d["stocks"].values()
        for pick in rows
        for field in pick
    )
