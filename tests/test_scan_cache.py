import pandas as pd
from dashboard.components import scan_cache


def test_scan_requires_matching_session_and_inputs(tmp_path, monkeypatch):
    monkeypatch.setattr(scan_cache, "OUTPUT", tmp_path / "scan.parquet")
    monkeypatch.setattr(scan_cache, "DATA_DIR", tmp_path)
    db = tmp_path / "prices.db"
    monkeypatch.setattr(scan_cache, "DATABASE_PATH", db)
    db.write_bytes(b"original")
    rows = pd.DataFrame({"symbol": ["A", "B"], "score": [1., 2.]})
    day = "2026-12-18"
    assert scan_cache.read_scan(day) is None
    scan_cache.publish(rows, day)
    pd.testing.assert_frame_equal(scan_cache.read_scan(day), rows)
    assert scan_cache.read_scan("2026-12-17") is None
    db.write_bytes(b"revision")
    assert scan_cache.read_scan(day) is None
