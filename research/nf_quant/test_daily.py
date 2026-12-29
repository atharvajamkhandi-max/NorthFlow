import numpy as np
import pandas as pd
import pytest
from .daily import generate, public, atomic, validate, updates
from .engine import choose


def example():
    return pd.DataFrame(
        dict(
            status="Eligible",
            momentum=np.arange(25) / 100,
            impulse=0.12,
            pullback=-0.03,
            close=100.0,
            volumeX=1.2,
            classification=np.repeat(list("ABCDE"), 5),
            above=True,
            priorAbove=False,
            trend=np.arange(25) / 100,
            priorTrend=0.05,
        ),
        index=["s" + str(i) for i in range(25)],
    )


def test_horizon_and_fallback():
    a = {"a": 0}
    assert choose(["a", "b"], a, 20, True) == ["b", "a"]
    assert choose(["a", "b"], {"a": 0}, 21, True) == ["a", "b"]


def test_tracking_and_censoring():
    x = example()
    bars = {s: [108, 96, 101, 100] for s in x.index}
    batches = []
    for i in range(25):
        b = generate(str(i), x, batches, bars)
        if i == 0:
            assert not b["active"] and all(r["mentions"] == 1 for r in b["picks"])
        if i == 1:
            assert b["picks"][0]["mentions"] == 2 and b["picks"][5]["mentions"] == 1
            assert b["picks"][0]["previous"] == "0"
            assert len({r["symbol"] for r in b["picks"]}) == 10
        if i == 20:
            assert b["picks"][0]["window"] == 20 and b["picks"][0]["mentions"] == 21
        batches.append(b)
    out = public(b, batches[:-1])
    first = out["history"][-1]["outcome"]
    assert (
        first["age"] == 20
        and first["high"] == 8
        and first["low"] == -4
        and first["touch"] == 1
    )
    assert out["monitoring"]["discovery"]["n"] == 25
    assert all(v["broken"] for v in updates(batches[:1], {}).values())
    assert all(
        v["broken"]
        for v in updates(batches[:1], {s: [54, 48, 50, 50] for s in bars}).values()
    )


def test_failure_preserves_snapshot(tmp_path):
    dest = tmp_path / "ledger.json"
    atomic(dest, b"a", True)
    atomic(dest, b"a", True)
    with pytest.raises(FileExistsError):
        atomic(dest, b"b", True)
    assert dest.read_bytes() == b"a"
    with pytest.raises(ValueError):
        validate(dict(rows=[], day="2026-12-28", stocks=0), "2026-12-29")
    with pytest.raises(ValueError):
        validate(dict(rows=[], day="2026-12-28", stocks=0), "2026-12-28")
