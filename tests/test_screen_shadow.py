def test_shadow_uses_only_matured_cohorts():
    from analytics.screen_shadow import evaluate
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect("file:data/market_flow.db?mode=ro", uri=True)) as db:
        rows = evaluate(db, "9999-12-31")
        assert rows
        assert all(r["gross"] is None for r in rows[-15:])
        assert all(r["filled"] <= 20 for r in rows)
        cutoff = rows[-16]["day"]
        earlier = evaluate(db, cutoff)
        assert earlier[-1]["symbols"] == rows[-16]["symbols"]
        assert earlier[-1]["gross"] is None
