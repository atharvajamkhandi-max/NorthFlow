import sqlite3
from dashboard.data_quality import pipeline_status


def test_latest_session_and_retry_status():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE pipeline_logs(id INTEGER PRIMARY KEY, trade_date, status, stage, timestamp, message)")
    for table in ["daily_prices", "stock_metrics", "industry_metrics"]:
        conn.execute(f"CREATE TABLE {table}(date)")
        conn.execute(f"INSERT INTO {table} VALUES ('2026-12-21')")
    def record(day, status):
        conn.execute("INSERT INTO pipeline_logs VALUES(NULL, ?, ?, 'DAILY_PIPELINE_COMPLETE', '', '')", (day,status))
        return pipeline_status(conn)[0][1]
    assert record("2026-08-28", "FAILED") == "FAILED"
    assert record("2026-12-21", "SUCCESS") == "SUCCESS"
    assert record("2026-08-28", "FAILED") == "SUCCESS"
    assert record("2026-12-22", "FAILED") == "FAILED"
    assert record("2026-12-22", "SUCCESS") == "SUCCESS"
    assert pipeline_status(conn)[1].iloc[0].Prices == 1
