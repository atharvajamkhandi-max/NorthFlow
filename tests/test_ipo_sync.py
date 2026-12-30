import sqlite3

from scripts.sync_ipo_industries import DATA, read, sync


def test_ipo_sync_retry_and_preserve():
    db = sqlite3.connect(":memory:")
    with sqlite3.connect((DATA / "market_flow.db").as_uri()+"?mode=ro", uri=True) as src:
        for table in ("daily_prices","stocks","stock_classification_master_v3",
                      "stock_industry_exposure_v3","company_multi_industry_classification"):
            db.execute(src.execute("SELECT sql FROM sqlite_master WHERE name=?", (table,)).fetchone()[0])
    db.execute("""INSERT INTO stock_classification_master_v3(symbol,sector,industry)
                  VALUES('PEER','BEVERAGES & DISTILLERIES','Beer & Spirits')""")
    db.execute("INSERT INTO daily_prices(date,symbol,series,close,volume) VALUES('2027-01-01','NEW','SM',10,100)")
    listings = {"NEW": dict(company="Example Ltd",listed="2027-01-01",sme="True")}
    assert sync(db,listings,lambda _: {}) == ["NEW"]
    assert not db.execute("SELECT * FROM stocks").fetchall()
    assert sync(db,listings,lambda _: {"NEW":"Beverages: Alcoholic"}) == []
    assert sync(db,listings,lambda _: {"NEW":"Coal"}) == []
    assert db.execute("SELECT macro_sector,industry,sme_status,active FROM stocks").fetchall() == [
        ("BEVERAGES & DISTILLERIES","Beer & Spirits","SME",0)]
    for table in ("stock_classification_master_v3","stock_industry_exposure_v3","company_multi_industry_classification"):
        assert db.execute(f"SELECT count(*) FROM {table} WHERE symbol='NEW'").fetchone()[0] == 1


def test_ipo_mapping_mirrors():
    rules = read("ipo_mappings.csv")
    assert set(next(iter(rules.values()))) >= {"company","sector","industry"}
    with sqlite3.connect((DATA / "market_flow.db").as_uri()+"?mode=ro", uri=True) as db:
        for s, row in rules.items():
            assert db.execute("""SELECT sector,m.industry FROM stock_classification_master_v3 m
                JOIN stocks p USING(symbol) WHERE symbol=? AND p.macro_sector=m.sector
                AND p.industry=m.industry AND p.basic_industry=m.industry""",(s,)).fetchall() == [
                (row["sector"],row["industry"])]
