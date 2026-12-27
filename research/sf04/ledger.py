"""Isolated EOD research records. No network, schedulers or production DB handles."""

import datetime as dt
import hashlib, json, sqlite3
from pathlib import Path

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def canon(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(x):
    return hashlib.sha256(canon(x).encode()).hexdigest()


def now():
    return dt.datetime.now(IST)


class Journal:
    def __init__(self, folder, contract):
        self.contract = json.loads(canon(contract))
        self.sessions = self.contract["sessions"].copy()
        if (
            not self.sessions
            or self.sessions != sorted(set(self.sessions))
            or contract["h"] < 1
            or not all(
                contract.get(k)
                for k in ["version", "source_hash", "library_hash", "calendar_vintage"]
            )
        ):
            raise ValueError("Incomplete freeze")
        for s in self.sessions:
            dt.date.fromisoformat(s)
        path = Path(folder) / "research_sf04"
        path.mkdir(exist_ok=True, parents=True)
        self.db = sqlite3.connect(path / "journal.sqlite")
        self.db.executescript("""
    PRAGMA recursive_triggers=ON;
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,key TEXT UNIQUE,body TEXT,hash TEXT);
    CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'immutable'); END;
    CREATE TRIGGER IF NOT EXISTS no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'immutable'); END;
    """)
        self.version = contract["version"]
        self.pin = digest(self.contract)
        self._append("freeze", self.contract)

    def verify(self):
        prev = ""
        for key, body, h in self.db.execute(
            "select key,body,hash from events order by id"
        ):
            if digest([prev, key, body]) != h:
                raise ValueError("Journal integrity")
            prev = h
        return prev

    def read(self, k):
        r = self.db.execute(
            "select body,hash from events where key=?", (self.version + "/" + k,)
        ).fetchone()
        if r:
            return json.loads(r[0]), r[1]

    def _append(self, k, data):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            prev = self.verify()
            prior = self.read(k)
            if prior:
                if canon(prior[0]["data"]) != canon(data):
                    raise ValueError("Conflicting record")
                return prior[1]
            key = self.version + "/" + k
            body = canon(dict(recorded=now().isoformat(), config=self.pin, data=data))
            h = digest([prev, key, body])
            self.db.execute(
                "insert into events(key,body,hash) values(?,?,?)", (key, body, h)
            )
            return h

    def record(self, session, vintage, universe, signals, quality):
        t = now()
        if session != t.date().isoformat() or t.hour * 60 + t.minute < 930:
            raise ValueError("Only today after close")
        i = self.sessions.index(session)
        if i + self.contract["h"] >= len(self.sessions):
            raise ValueError("Incomplete exchange calendar")
        if t < dt.datetime.fromisoformat(self.read("freeze")[0]["recorded"]):
            raise ValueError("Clock")
        if (
            digest(self.contract) != self.pin
            or self.sessions != self.contract["sessions"]
        ):
            raise ValueError("Contract changed")
        if (
            not vintage
            or not quality
            or set(universe) != set(signals)
            or len(set(universe)) != len(universe)
        ):
            raise ValueError("Coverage")
        for v in signals.values():
            if (
                not {"features", "score", "selected", "reason", "analogues", "expected"}
                <= v.keys()
            ):
                raise ValueError("Incomplete signal")
            if v["selected"] and (
                quality != "ok" or v["score"] is None or not v["features"]
            ):
                raise ValueError("Unusable data")
            if any(a["matured"] >= session for a in v["analogues"]):
                raise ValueError("Unmatured reference")
        if quality == "ok" and not universe:
            raise ValueError("Missing candidates")
        return self._append(
            "signal/" + session,
            dict(
                session=session,
                vintage=vintage,
                universe=universe,
                signals=signals,
                quality=quality,
                maturity=self.sessions[i + self.contract["h"]],
            ),
        )

    def mature(self, session, vintage, outcomes):
        prior = self.read("signal/" + session)
        if not prior:
            raise ValueError("No forecast")
        data = prior[0]["data"]
        t = now()
        if t.isoformat()[:16] < data["maturity"] + "T15:30" or not vintage:
            raise ValueError("Too early or missing vintage")
        if set(outcomes) != set(data["signals"]):
            raise ValueError("Missing outcomes")
        for x in outcomes.values():
            if (
                x.get("as_of") != data["maturity"]
                or not x.get("quality")
                or ("net" not in x)
                or (x["quality"] == "ok" and x["net"] is None)
            ):
                raise ValueError("Outcome contract")
        return self._append(
            "actual/" + session,
            dict(signal=prior[1], outcomes=outcomes, vintage=vintage),
        )
