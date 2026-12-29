import json, sqlite3, shutil
from datetime import datetime, date, timedelta
import pytest
from . import pipeline as p
from . import schedule as s

D = "2026-12-24"
E = "2026-12-28"
NOW = datetime(2026, 12, 28, 19, tzinfo=p.IST)


def test_calendar():
    assert p.completed(NOW) == E and p.following(D) == E
    assert p.completed(NOW.replace(hour=15)) == D
    assert p.completed(NOW.replace(day=25)) == D
    assert p.completed(NOW.replace(day=8, month=11, hour=23)) == "2026-11-08"
    with pytest.raises(ValueError):
        p.trading(date(2028, 1, 1))


def test_lock(tmp_path):
    with p.exclusive(tmp_path / "job"), pytest.raises(
        sqlite3.OperationalError
    ), p.exclusive(tmp_path / "job"):
        pass
    with p.exclusive(tmp_path / "job"):
        pass


@pytest.mark.parametrize("kind", ["split", "bonus"])
def test_events(kind):
    r = dict(id="X", price=100, key="K", symbol="old")
    a = [dict(picks=[r])]
    e = {(E, "X"): dict(kind=kind, factor=2)}

    def mark(bar, ev=e):
        return p.marks(a, {"new": bar}, {"X": "new"}, ev, E)["K"]

    z = mark([54, 49, 53, 50])
    assert z["peak"] == 108 and z["touch"] == 1 and z["end"] == pytest.approx(6)
    assert mark([100, 97, 99, 100], {(E, "X"): dict(kind="rename")})["symbol"] == "new"
    assert mark([100, 97, 99, 100], {(E, "X"): dict(kind="merger")})["broken"]
    assert mark(None)["broken"] and mark([54, 49, 53, 50], {})["broken"]
    assert mark([200, 98, 99, 100], {})["broken"]
    a.append(dict(picks=[], active={"K": z}))
    assert mark([56, 49, 54, 53], {})["high"] == pytest.approx(12)


def fixture(path, day):
    d = date.fromisoformat(day)
    days = []
    while len(days) < 24:
        if p.trading(d):
            days.insert(0, str(d))
        d -= timedelta(days=1)
    data = path / day / "data"
    data.mkdir(parents=True)
    db = data.parent / "market_flow.db"
    rows = [
        dict(
            symbol=str(i),
            macro_sector=str(i % 5),
            pattern="test",
            close=123.0,
            file=f"{i}-{day}",
        )
        for i in range(2000)
    ]
    con = sqlite3.connect(db)
    con.execute(
        "create table daily_prices(date,symbol,series,close,high,low,volume,turnover,previous_close)"
    )
    con.executemany(
        "insert into daily_prices values(?,?,?,?,?,?,?,?,?)",
        (
            (t, r["symbol"], "EQ", 100 + i, 101 + i, 99 + i, 200000, 22000000, 99 + i)
            for i, t in enumerate(days)
            for r in rows
        ),
    )
    con.commit()
    con.close()
    market = p.encode(dict(rows=rows, day=day, stocks=len(rows)))
    p.atomic(data / "market.json", market)
    for r in sorted(rows, key=lambda x: x["symbol"])[:10]:
        p.atomic(data / (r["file"] + ".json"), p.encode([[day, 121, 124, 119, 123]]))
    info = dict(
        day=day,
        source="test",
        observedAt=day + "T15:30:00+05:30",
        complete=True,
        ids={str(i): f"IN{i:010d}" for i in range(2000)},
        actions=[],
        marketSHA=p.digest(market),
        dbSHA=p.digest(db.read_bytes()),
    )
    info["from"] = days[0]
    p.atomic(data / "integrity.json", p.encode(info))
    return data, db


def test_restart_recovery(tmp_path, monkeypatch):
    root = tmp_path / "state"
    inbox = tmp_path / "inbox"
    dest = tmp_path / "build/data"
    first, db = fixture(inbox, D)
    monkeypatch.setattr(s.time, "sleep", lambda n: None)
    with pytest.raises(FileNotFoundError):
        s.run(root, inbox, dest, NOW, D)
    assert not dest.exists()
    old = (root / p.VERSION / D / "signals.json").read_bytes()
    assert json.loads(old)["picks"][0]["price"] == 123
    data, db = fixture(inbox, E)
    with monkeypatch.context() as a:
        a.setattr(
            p, "atomic", lambda *args: (_ for _ in ()).throw(OSError("disk full"))
        )
        with pytest.raises(OSError):
            s.run(root, inbox, dest, NOW, D)
    assert not (root / p.VERSION / E).exists()
    assert s.run(root, inbox, dest, NOW, D)
    doc = s.manifest(dest.parent)
    assert not (dest / "integrity.json").exists()
    assert old == (root / p.VERSION / D / "signals.json").read_bytes()
    rebuilt = tmp_path / "new-checkout"
    shutil.copytree(root / p.VERSION, rebuilt / p.VERSION)
    assert (
        p.process(rebuilt / p.VERSION, data, db, E) == (dest / "q2.json").read_bytes()
    )
    p.atomic(rebuilt / "published.json", p.encode(doc))
    assert not s.run(rebuilt, inbox, dest, NOW, D)
    b = json.loads((dest / "q2.json").read_bytes())
    assert b["health"]["distinct"] == 10 and b["health"]["repeats"] == 5
    assert b["history"][0]["outcome"]["age"] == 1
    assert all("id" not in x for x in b["history"] + b["picks"])
    (root / p.VERSION / D / "signals.json").write_bytes(b"damaged")
    with pytest.raises(ValueError):
        p.archive(root / p.VERSION)
    (data / "market.json").write_text("{}")
    with pytest.raises(KeyError):
        p.process(rebuilt / p.VERSION, data, db, E)
    assert s.manifest(dest.parent) == doc


def test_producer(tmp_path):
    from .handoff import attach

    data, db = fixture(tmp_path, E)
    manifest = data / "integrity.json"
    info = json.loads(manifest.read_bytes())
    info.pop("dbSHA")
    info.pop("marketSHA")
    evidence = tmp_path / "evidence.json"
    p.atomic(evidence, p.encode(info))
    assert attach(data.parent, evidence) == "approved-close-" + E
    bad = dict(info, observedAt=E + "T15:00:00+05:30")
    p.atomic(evidence, p.encode(bad))
    isolated, _ = fixture(tmp_path / "bad", E)
    isolated.joinpath("integrity.json").rename(tmp_path / "old.json")
    with pytest.raises(ValueError, match="timestamp"):
        attach(isolated.parent, evidence)


def test_missed_and_stale(tmp_path):
    data, db = fixture(tmp_path, E)
    with pytest.raises(ValueError):
        p.load_inputs(data, db, D, False)
    info = json.loads((data / "integrity.json").read_bytes())
    info["complete"] = False
    p.atomic(data / "integrity.json", p.encode(info))
    with pytest.raises(ValueError):
        p.load_inputs(data, db, E, False)
    with pytest.raises(ValueError):
        p.identities(
            [dict(symbol="0"), dict(symbol="1")],
            dict(info, ids={"0": "IN0000000001", "1": "IN0000000001"}),
            [E],
            False,
        )
    with pytest.raises(ValueError):
        p.compute(
            json.loads((data / "market.json").read_bytes()),
            info,
            "sig",
            [dict(day="2026-12-23")],
            db,
            False,
        )


def test_maturity():
    from research.nf_quant.test_daily import example

    x = example()
    prior = []
    bars = {s: [108, 97, 103, 103] for s in x.index}
    for i in range(64):
        for s in bars:
            bars[s][3] = 100
        for s in bars:
            bars[s][2] = 100
        b = p.generate(
            str(i),
            x,
            prior,
            bars,
            outcome_fn=lambda *_: p.marks(
                prior, bars, {k: k for k in bars}, {}, str(i)
            ),
        )
        for r in b["picks"]:
            r["id"] = r["symbol"]
        b["evidence"] = {}
        b["signature"] = "x"
        prior.append(b)
    b = prior.pop()
    f = json.loads(p.present(b, prior, {}))
    assert len(f["history"]) == 600 and f["monitoring"]["continuation"]["n"] == 205
    assert f["monitoring"]["discovery"]["hits"] == [100, 100, 0, 0, 0]
    assert f["history"][-1]["outcome"]["age"] == 20
