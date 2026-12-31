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
    next_day = c.following(last)
    assert poll.target(db.parent, datetime.fromisoformat(next_day+"T23:00:00+05:30")) == next_day
    assert poll.target(db.parent, datetime.fromisoformat(last+"T23:00:00+05:30")) == ""


def test_analysis_packaging_and_failure_recovery(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setenv("NF_INPUT_MODE","analysis")
    monkeypatch.setenv("NF_REUSE_AUTHORIZED","yes")
    monkeypatch.setattr(daily,"now",lambda: AT)
    s = dict(c.plan({},AT,D), mode="analysis", snapshot="a"*40, sourceCommit="b"*40)
    daily.APP.mkdir()
    feed = dict(day=E, model="NF-Q2", mode="analysis", replay=False,
                picks=[], history=[], created=AT.isoformat())
    def prepare(*args):
        c.write(daily.OUTPUT/"market.json",dict(day=E))
        return feed
    monkeypatch.setattr(bridge,"prepare",prepare)
    monkeypatch.setattr(bridge,"receipt",lambda *a:dict(day=E,mode="analysis"))
    def launch(*args,**kwargs):
        if args[0:2]==("npm","run"):
            import shutil
            shutil.copytree(daily.OUTPUT, daily.APP/"dist/data", dirs_exist_ok=True)
    monkeypatch.setattr(daily,"launch",launch)
    daily.build(s)
    doc = c.read(Path("candidate.json"))
    assert s["history"]=="withheld" and s["sealed"]==E and s["publication"]=="pending"
    with pytest.raises(OSError):
        def fail(*args):
            raise OSError("simulated failed upload")
        release.publish(s,doc,probe=lambda _:None,run=fail)
    assert not (c.ROOT/"published").exists()
    assert c.probe(AT,D)
    retry=c.read(c.STATUS)
    assert retry["snapshot"]==s["snapshot"] and retry["retries"]==1
    daily.OUTPUT.rename(tmp_path/"previous-attempt")
    daily.build(retry)
    assert c.read(Path("candidate.json"))==doc
    release.publish(retry,doc,probe=lambda _:"test-version",run=lambda *a:None,pause=lambda _:None)
    assert not c.probe(AT,D)


def test_attested_listing_reuse(tmp_path):
    from .intake import listed_issuers
    from scripts.update_nse_listings import FILES
    info = dict(day=E, hashes={})
    assert listed_issuers(tmp_path,info) is info
    header = b"SYMBOL,NAME OF COMPANY,SERIES,DATE OF LISTING,ISIN NUMBER\n"
    for name, row in zip(FILES, [b"RELIANCE,Reliance Industries Limited,EQ,29-Nov-1995,INE002A01018\n", b""]):
        raw=header+row
        (tmp_path/name).write_bytes(raw)
        info["hashes"][name]=c.sha(raw)
    enriched=listed_issuers(tmp_path,info)
    assert enriched["ids"]=={"RELIANCE":"INE002A01018"}
    assert "actions" not in enriched and "complete" not in enriched
    with pytest.raises(ValueError, match="Ambiguous"):
        listed_issuers(tmp_path,{**info,"ids":{"RELIANCE":"invalid"}})
    (tmp_path/FILES[0]).write_bytes(header)
    with pytest.raises(ValueError, match="Changed"):
        listed_issuers(tmp_path, info)


def test_incremental_benchmark_uses_actual_prior_closes(tmp_path):
    import pandas as pd
    from contextlib import closing
    from database.db import Database
    from config.settings import BENCHMARK_INDEX
    from pipeline.update_market_data import MarketDataUpdater
    from providers.nse_provider import NSEProvider
    db=Database(tmp_path/"benchmark.db")
    db.initialize_schema()
    provider=NSEProvider()
    provider.verified_close=True
    days=["2026-11-30"]
    while len(days)<21:
        days.append(c.following(days[-1]))
    def bar(i):
        return dict(date=days[i],index_name=BENCHMARK_INDEX,open=100+i,high=101+i,
                    low=99+i,close=100+i)
    db.insert_or_replace_df("market_benchmark",pd.DataFrame([bar(i) for i in range(20)]))
    provider.get_index_data=lambda **_: pd.DataFrame([bar(20)])
    updater=MarketDataUpdater(db,provider)
    updater.sync_benchmark_data(days[-1], days[-1])
    with closing(db.get_connection()) as conn:
        values=conn.execute("SELECT return_1d,return_5d,return_20d FROM market_benchmark ORDER BY date DESC LIMIT 1").fetchone()
        assert tuple(values)==pytest.approx([(120/119-1)*100,(120/115-1)*100,20])
        conn.execute("DELETE FROM market_benchmark WHERE date=?", [days[6]])
        conn.commit()
    with pytest.raises(ValueError,match="Incomplete benchmark"):
        updater.sync_benchmark_data(days[-1], days[-1])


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
