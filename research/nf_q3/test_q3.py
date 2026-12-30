import io, json, os
from datetime import datetime, timedelta
import pytest
from . import control as c, daily, release, intake
from research.nf_q2.pipeline import marks

D = "2026-12-28"
E = "2026-12-29"
AT = datetime.fromisoformat(E + "T16:00:00+05:30")


def test_calendar(monkeypatch):
    assert c.expected(AT) == E
    assert c.expected(AT - timedelta(minutes=1)) == D
    assert c.expected(AT.replace(day=27)) == "2026-12-24"
    t = AT.replace(month=11, day=8, hour=19)
    monkeypatch.setenv("NF_SPECIAL_CLOSES", '{"2026-11-08":"18:45"}')
    assert (
        c.expected(t) == "2026-11-06"
        and c.expected(t + timedelta(minutes=15)) == "2026-11-08"
    )
    assert c.plan(dict(published=E), AT, D) is None
    assert c.plan(dict(sealed=D), AT, "2026-12-24")["session"] == E
    assert c.plan(dict(sealed=E), AT, D)["session"] == E


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("NF_FEED_AUTHORIZED", "yes")
    monkeypatch.setenv("NF_FEED_BASE", "https://provider.test")
    monkeypatch.delenv("NF_BHAV_BASE", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    return c.plan({}, AT, D)


def test_wait_retry_and_late_arrival(local, monkeypatch):
    def missing(*args):
        raise c.Waiting("delayed")

    monkeypatch.setattr(c, "receive", missing)
    assert not c.probe(AT, D) and c.read(c.STATUS)["acquisition"] == "waiting"

    def complete(day, s):
        c.checkpoint(s, "validation", acquisition="received")

    monkeypatch.setattr(c, "receive", complete)
    assert c.probe(AT, D)
    s = c.read(c.STATUS)
    assert s["retries"] == 1 and s["stage"] == "validation"


def test_acquire_and_correction(local):
    evidence = dict(
        day=E,
        source="fixture",
        complete=True,
        observedAt=E + "T15:30:00+05:30",
        hashes={k: c.sha(b"body") for k in ["bhav", "indices", "caps"]},
    )

    def get(base, name, token):
        return json.dumps(evidence).encode() if name.endswith(".json") else b"body"

    c.receive(E, local, get)
    assert (c.INBOX / E / "caps.csv").read_bytes() == b"body"
    evidence["hashes"]["bhav"] = "bad"
    with pytest.raises(ValueError, match="digest"):
        c.receive(E, local, get)
    evidence["corrections"] = {D: "revised"}
    with pytest.raises(ValueError, match="correction"):
        c.receive(E, local, get)
    assert len(list((c.ROOT / "journal/corrections" / D).glob("*.json"))) == 1
    with pytest.raises(ValueError):
        c.fetch("http://provider", "x")


def test_actual_parser_and_validation():
    import pandas as pd

    df = pd.DataFrame(
        dict(
            SYMBOL=["T" + str(i) for i in range(2000)],
            SERIES="EQ",
            DATE1="29-Dec-2026",
            PREV_CLOSE=100,
            OPEN_PRICE=101,
            HIGH_PRICE=103,
            LOW_PRICE=99,
            CLOSE_PRICE=102,
            TTL_TRD_QNTY=10000,
            TURNOVER_LACS=10.2,
            DELIV_QTY=5000,
            DELIV_PER=50,
        )
    )
    info = dict(
        rows=len(df),
        actions=[],
        ids={s: "INE002A01018" for s in df.SYMBOL},
        master={s: dict(series="EQ") for s in df.SYMBOL},
    )
    raw = lambda f: f.to_csv(index=False).encode()
    assert intake.isin("INE002A01018") and not intake.isin("INE002A01019")
    q = intake.bhav(raw(df), E, info, {})
    assert q.close.iloc[0] == 102 and q.turnover.iloc[0] == pytest.approx(1020000)
    for k, v in [
        ("DATE1", "28-Dec-2026"),
        ("LOW_PRICE", 104),
        ("CLOSE_PRICE", 0),
        ("SYMBOL", "T1"),
        ("TURNOVER_LACS", 1),
        ("DELIV_QTY", 15000),
        ("SERIES", "XX"),
    ]:
        bad = df.copy()
        bad.loc[0, k] = v
        with pytest.raises(ValueError):
            intake.bhav(raw(bad), E, info, {})
    with pytest.raises(ValueError, match="discontinuity"):
        intake.bhav(raw(df), E, info, {"T0": (10, None)})
    with pytest.raises(ValueError):
        intake.bhav(raw(df.iloc[:-1]), E, info, {})


def test_thresholds():
    p = [dict(picks=[dict(key="k", id="id", price=100)])]
    a = marks(p, {"A": [110, 99, 105, 100]}, {"id": "A"}, {}, D)["k"]
    assert a["touches"] == {"5": 1, "7": 1, "10": 1, "15": None, "20": None}
    p.append(dict(picks=[], active={"k": a}))
    b = marks(p, {"A": [120, 101, 112, 105]}, {"id": "A"}, {}, E)["k"]
    assert b["touches"]["20"] == 2 and b["touches"]["7"] == 1
    assert b["high"] == pytest.approx(20) and b["end"] == pytest.approx(12)


def test_failed_publication_and_fast_exit(local):
    s = dict(local, stage="publication", sealed=E, version="old")
    calls = []
    doc = dict(day=E, release="abc")
    with pytest.raises(ValueError):
        release.publish(
            s,
            doc,
            probe=lambda _: None,
            run=lambda *a: calls.append(a[0]),
            pause=lambda _: None,
        )
    assert calls == ["deploy", "rollback"] and not c.STATUS.exists()

    def fails(*a):
        raise OSError("storage")

    with pytest.raises(OSError):
        release.publish(s, doc, probe=lambda _: "new", save=fails)
    release.publish(
        s, doc, probe=lambda _: "new", run=lambda *_: pytest.fail("duplicate")
    )
    assert not c.probe(AT, D)
    assert c.read(c.STATUS)["version"] == "new"
    with pytest.raises(ValueError):
        release.check("https://test.workers.dev")


def test_sequential_recovery_and_failed_build(local, monkeypatch):
    s = c.plan({}, AT, "2026-12-24")
    order = []
    monkeypatch.setattr(daily, "restore", lambda: None)
    monkeypatch.setattr(daily, "calculate", lambda x: order.append(x["session"]))
    monkeypatch.setattr(daily, "save", lambda x: x.update(sealed=x["session"]))
    monkeypatch.setattr(daily, "receive", lambda *a: None)

    def export(x, reuse):
        if x["session"] == E:
            raise RuntimeError("broken build")

    monkeypatch.setattr(daily, "export", export)
    with pytest.raises(RuntimeError):
        daily.build(s)
    assert order == [D, E] and s["sealed"] == D and not s.get("published")
