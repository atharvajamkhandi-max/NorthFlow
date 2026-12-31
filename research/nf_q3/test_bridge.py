from datetime import datetime
from pathlib import Path
import json
from urllib.error import HTTPError
import pytest

from . import control as c, release, poll, daily, bridge

D, E = "2026-12-28","2026-12-29"
AT = datetime.fromisoformat(E+"T16:00:00+05:30")


def test_public_pointer_is_pinned(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("NF_REUSE_AUTHORIZED","yes")
    requests=[]
    def get(base,name):
        requests.append(name)
        return {"nf2-data/sessions.json":json.dumps({E:"a"*40}).encode(),
                "status.json":json.dumps({"day":E}).encode(),"source":b"b"*40+b"\n"}[name]
    s=c.plan({},AT,D)
    c.published_source(s,get)
    assert s["sourceCommit"]=="b"*40 and s["snapshot"]=="a"*40
    c.published_source(s,get)
    assert len(requests)==3
    for bad in ["main","..", "a"*40+"\nX=yes"]:
        with pytest.raises(ValueError):
            c.revision(bad)
    with pytest.raises(c.Waiting):
        c.published_source(dict(session=D),get)
    monkeypatch.delenv("NF_REUSE_AUTHORIZED")
    with pytest.raises(ValueError):
        c.published_source(s,get)


def test_no_cross_mode_seed_or_unconfirmed_receipt(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("NF_INPUT_MODE","analysis")
    s=dict(mode="enhanced",stage="complete",published=E,sealed=E,version="v")
    c.write(c.STATUS,s)
    with pytest.raises(ValueError,match="Separate"):
        c.probe(AT,D)
    c.write(c.STATUS,{**s,"mode":"analysis"})
    with pytest.raises(ValueError,match="receipt"):
        c.probe(AT,D)
    c.write(c.ROOT/"published"/(E+".json"),dict(day=E,version="v"))
    assert c.probe(AT,D) is False


def test_access_denies_anonymous():
    class Probe:
        def __init__(self,leak): self.leak=leak
        def open(self, req, timeout):
            if req.full_url.endswith(self.leak):
                from io import BytesIO
                return BytesIO(b"exposed")
            raise HTTPError(req.full_url,403,"denied",{},None)
    release.require_protection("https://closed.test",Probe("absent"))
    with pytest.raises(ValueError,match="Anonymous"):
        release.require_protection("https://closed.test",Probe("q2.json"))


def test_adhoc_calendar(monkeypatch):
    monkeypatch.setenv("NF_SPECIAL_CLOSES",'{"2026-12-27":"19:00","2026-12-28":null}')
    assert c.expected(AT.replace(day=27,hour=19,minute=29)) == "2026-12-24"
    assert c.expected(AT.replace(day=28)) == "2026-12-27"
    assert c.following("2026-12-27")==E
    with pytest.raises(ValueError):
        poll.target(Path("."),AT,"2026-12-30")
    with pytest.raises(ValueError):
        poll.target(Path("."),AT,"$(echo test)")


def test_actual_source_when_available():
    db=Path("data/market_flow.db")
    if not db.is_file():
        pytest.skip("Rolling source absent")
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect(db.resolve().as_uri()+"?immutable=1",uri=True)) as con:
        last=con.execute("select max(date) from daily_prices").fetchone()[0]
    if last!=E:
        pytest.skip("Dated fixture has rolled")
    assert poll.target(db.parent,AT.replace(day=31))=="2026-12-30"
    assert poll.target(db.parent,AT)==""


def test_analysis_refuses_code_or_symlinks(tmp_path):
    s=dict(session=E,sourceCommit="a"*40)
    (tmp_path/"source").write_text("b"*40)
    with pytest.raises(ValueError,match="revision"):
        bridge.prepare(tmp_path,None,tmp_path/"dest",s)
    (tmp_path/"source").write_text("a"*40)
    c.write(tmp_path/"status.json",dict(day=D))
    c.write(tmp_path/"market.json",{})
    with pytest.raises(ValueError,match="snapshot"):
        bridge.prepare(tmp_path,None,tmp_path/"dest",s)
