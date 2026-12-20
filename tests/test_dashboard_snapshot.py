"""A hosted fallback must use committed bytes and remain read-only."""
from contextlib import closing
import hashlib
import sqlite3

import pytest

from database import dashboard_snapshot as snapshots
from database.db import Database, dashboard_snapshot


def test_recovers_verified_snapshot_without_writing_checkout(tmp_path, monkeypatch):
    original = tmp_path / "original.db"
    with closing(sqlite3.connect(original)) as conn:
        conn.execute("CREATE TABLE daily_prices(date TEXT)")
        conn.execute("INSERT INTO daily_prices VALUES ('2026-12-18')")
        conn.commit()
    data = original.read_bytes()
    key = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    monkeypatch.setattr(snapshots, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(snapshots, "_published_blob", lambda: (key, None))
    monkeypatch.setattr(snapshots, "_git", lambda *_: data)
    path = snapshots.published_snapshot()
    handle = dashboard_snapshot.set(path)
    try:
        assert Database().get_existing_price_dates() == ["2026-12-18"]
        with closing(Database().get_connection()) as conn:
            with pytest.raises(sqlite3.OperationalError, match="readonly"):
                conn.execute("DELETE FROM daily_prices")
    finally:
        dashboard_snapshot.reset(handle)
    assert path.read_bytes() == data and original.read_bytes() == data


def test_rejects_changed_download(tmp_path, monkeypatch):
    monkeypatch.setattr(snapshots, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(snapshots, "_published_blob", lambda: ("0" * 40, None))
    monkeypatch.setattr(snapshots, "_git", lambda *_: b"wrong blob")
    with pytest.raises(ValueError, match="changed"):
        snapshots.published_snapshot()
