import datetime as dt
import sqlite3
import pandas as pd
import numpy as np
import pytest
from . import ledger as l
from .library import W, S1, G1, movement, ROOT, OLD
from .learn import retrieve


def test_journal(tmp_path, monkeypatch):
    d = ["2026-12-24", "2026-12-28", "2026-12-29"]
    day = lambda i: dt.datetime.fromisoformat(d[i] + "T18:00:00+05:30")
    monkeypatch.setattr(l, "now", lambda: day(0))
    cfg = dict(
        version="fixture",
        sessions=d,
        calendar_vintage="fixture",
        source_hash="a",
        library_hash="b",
        h=1,
    )
    j = l.Journal(tmp_path, cfg)
    signals = {
        "S": dict(
            features=["a"],
            score=0.5,
            expected=0.01,
            analogues=[],
            reason="test",
            selected=True,
        )
    }
    args = (d[0], "v1", ["S"], signals, "ok")
    a = j.record(*args)
    assert j.record(*args) == a
    with pytest.raises(ValueError):
        j.record(d[0], "v2", ["S"], signals, "ok")
    out = {"S": dict(net=0.02, quality="ok", as_of=d[1])}
    with pytest.raises(ValueError):
        j.mature(d[0], "v", out)
    monkeypatch.setattr(l, "now", lambda: day(1))
    with pytest.raises(ValueError):
        j.record(*args)
    assert j.mature(d[0], "v", out) == j.verify()
    with pytest.raises(sqlite3.IntegrityError):
        j.db.execute("delete from events")
    j.db.rollback()
    with pytest.raises(ValueError):
        l.Journal(tmp_path, dict(cfg, source_hash="changed"))


def test_overlap():
    d = pd.DataFrame(
        dict(symbol=["A", "A", "B", "A"], pos=[1, 18, 9, 21], detected=[2, 19, 11, 24])
    )
    assert set(movement(d)) == {0, 2, 3}


def test_no_future_features():
    assert not any(
        k.startswith(
            (
                "exit",
                "peak",
                "f5",
                "future",
                "net",
                "outcome",
                "hit",
                "fail",
                "end",
                "detected",
                "event",
            )
        )
        for k in S1 + G1
    )
    d = pd.DataFrame(dict(symbol=["A"] * 100, pos=np.arange(100), v=np.arange(100)))
    refs, _ = retrieve(d[:70], d[93:], ["v"], 20)
    assert all(
        min(abs(i - j) for i in row if i >= 0 for j in row if j >= 0 and i != j) >= 20
        for row in refs
    )
    with pytest.raises(AssertionError):
        retrieve(d[:75], d[93:], ["v"], 20)


@pytest.mark.skipif(not (W / "pairs.parquet").exists(), reason="Local evidence")
def test_library():
    a = pd.read_parquet(W / "stocks.parquet")
    p = pd.read_parquet(W / "pairs.parquet")
    case = a.loc[p.case].reset_index(drop=True)
    control = a.loc[p.control].reset_index(drop=True)
    assert (case.date == control.date).all() and (case.sector == control.sector).all()
    assert (case.net20 >= 0.05).all() and (control.net20 <= 0).all()
    assert (case.detected > case.date).all() and (case.detected <= case.end20).all()
    b = pd.read_parquet(OLD / "bars.parquet")
    j = b.close.columns.get_indexer(case.symbol)
    i = case.pos.values
    assert (
        b.high.values[b.index.get_indexer(case.detected), j] / b.open.values[i + 1, j]
        >= 1.07 - 1e-10
    ).all()
    assert np.allclose(case.path5, b.close.values[i - 5, j] / b.close.values[i, j] - 1)


@pytest.mark.skipif(not (W / "predictions.parquet").exists(), reason="Local forecasts")
def test_library_vintage():
    x = pd.read_parquet(W / "predictions.parquet")
    assert x.date.max() < pd.Timestamp("2027-01-01")
    for k, g in x.groupby("pool"):
        assert (g.latestTrain < g.date).all()
        for r in g.iloc[::103].itertuples():
            dates = [pd.Timestamp(v[:8]) for v in r.refs]
            assert len(dates) == len(set(dates)) and max(dates) <= r.latestTrain


def test_capture(tmp_path, monkeypatch):
    from .eod import contract_code, capture
    from .run import signature

    sessions = pd.bdate_range("2027-01-01", periods=200).strftime("%Y-%m-%d").tolist()
    at = lambda i: dt.datetime.fromisoformat(sessions[i] + "T19:00:00+05:30")
    monkeypatch.setattr(l, "now", lambda: at(0))
    a = tmp_path / "library.parquet"
    pd.DataFrame(
        [
            dict(
                pos=i,
                id=str(i),
                matured="2026-09-01",
                symbol=str(i),
                y=0.01,
                **dict.fromkeys(S1, float(i))
            )
            for i in range(40)
        ]
    ).to_parquet(a)
    cfg = dict(
        version="fixture",
        pool="continuation",
        h=20,
        sessions=sessions,
        start=sessions[146],
        last=sessions[179],
        calendar_vintage="fixture",
        source_hash=contract_code(),
        library_hash=signature([a]),
    )
    j = l.Journal(tmp_path, cfg)
    packet = dict(
        universe=["TEST"],
        session=sessions[146],
        quality="ok",
        vintage="fixture",
        available_at=at(146).isoformat(),
        rows=[
            dict(date=sessions[146], symbol="TEST", pos=300, **dict.fromkeys(S1, 1.0))
        ],
    )
    monkeypatch.setattr(l, "now", lambda: at(146))
    assert capture(j, packet, a) == capture(j, packet, a)
    assert j.read("signal/" + sessions[146])[0]["data"]["signals"]["TEST"]["selected"]
    with pytest.raises(ValueError):
        capture(j, dict(packet, session=sessions[145]), a)
    with pytest.raises(ValueError):
        capture(j, dict(packet, available_at=at(147).isoformat()), a)
    j.db.close()


def test_ui_contract():
    import json

    data = json.loads((ROOT / "terminal.json").read_text())
    assert len(data["sectors"]) == 16 and len(data["stocks"]) > 0
    for s in data["stocks"] + data["sectors"]:
        assert len(s["pre"]) == 21 and "after" not in s
        assert all(
            len(c["after"]) == 20 and c["date"] < data["day"] for c in s["cases"]
        )
        if s["kind"] == "stock":
            assert s["bars"][-1][0] == data["day"]
