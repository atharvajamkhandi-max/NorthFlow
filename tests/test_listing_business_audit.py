"""Regression checks for the December 2026 NSE listing review."""
import sqlite3

from scripts.sync_ipo_industries import DATA, read


def test_listing_review():
    audit = read("ipo_business_audit.csv")
    assert len(audit) == 529
    assert audit["MILKYMIST"]["sector"] == "DAIRY & MILK PRODUCTS"
    assert audit["DHOOTTRANS"]["sector"] == "AUTO ANCILLARIES"
    assert audit["CARLINDIA"]["industry"] == "Beer & Spirits"
    with sqlite3.connect((DATA / "market_flow.db").as_uri()+"?mode=ro", uri=True) as db:
        for symbol, row in audit.items():
            assert row["reference"].startswith("https://")
            if row["status"] not in ("corrected", "closest peer"):
                continue
            assert row["activity"]
            match = db.execute("""
                SELECT m.sector,m.industry FROM stock_classification_master_v3 m
                JOIN stocks s USING(symbol)
                JOIN stock_industry_exposure_v3 e USING(symbol)
                WHERE m.symbol=? AND m.sector=s.macro_sector AND m.industry=s.industry
                AND m.industry=e.industry AND m.sector=e.sector
            """,(symbol,)).fetchall()
            assert match == [(row["sector"],row["industry"])], symbol
