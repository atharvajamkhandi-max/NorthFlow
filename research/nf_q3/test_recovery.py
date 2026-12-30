"""Local private-state checkout and failure boundaries. No cloud writes."""

import subprocess
from pathlib import Path
import pytest
from . import control as c, daily


def test_private_checkout(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "emptyconfig"))

    def git(*args):
        return subprocess.run(["git", *args], capture_output=True, check=True).stdout

    git("init", "--bare", "remote.git")
    git("init", "-b", "private-state", "private")
    git("-C", "private", "remote", "add", "origin", str(tmp_path / "remote.git"))
    c.write(c.STATUS, dict(sealed="2026-12-29"))
    c.persist(["journal"])
    git("-C", "private", "sparse-checkout", "set", "journal")
    c.write(c.ROOT / "source/2026-12-29/receipt.json", {"key": 1})
    c.persist(["source/2026-12-29"])
    git("clone", "-b", "private-state", "remote.git", "restored")
    assert c.read(Path("restored/source/2026-12-29/receipt.json")) == {"key": 1}
    assert c.read(Path("restored/journal/status.json"))["sealed"] == "2026-12-29"


def test_corrupt_database(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c.write(c.STATUS, dict(sealed="2026-12-29"))
    with pytest.raises(ValueError, match="Missing private"):
        daily.restore()
    c.write(c.ROOT / "rolling/market_flow.db", b"damaged")
    with pytest.raises(ValueError, match="digest"):
        daily.restore()


def test_series_and_retry_clock(monkeypatch):
    monkeypatch.delenv("NF_SPECIAL_CLOSES", raising=False)
    with pytest.raises(ValueError, match="special close"):
        c.close_time(c.date(2027, 10, 29))
    # Even a delayed cron observes the correct date after midnight IST.
    at = c.datetime.fromisoformat("2026-12-30T07:17:00+05:30")
    assert (
        c.plan(dict(sealed="2026-12-29", published="2026-12-28"), at, "2026-12-24")[
            "session"
        ]
        == "2026-12-29"
    )
    assert c.plan(dict(published="2026-12-29"), at, "2026-12-24") is None
