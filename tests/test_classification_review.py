"""Cross-check the live taxonomy, including symbol collisions and the public exports."""
import sqlite3

import pandas as pd

from config.settings import DATA_DIR, DATABASE_PATH


def test_reviewed_businesses():
    with sqlite3.connect(f"{DATABASE_PATH.as_uri()}?mode=ro", uri=True) as db:
        actual = pd.read_sql("SELECT symbol,macro_sector,industry FROM stocks", db).set_index("symbol")
    review = pd.read_csv(DATA_DIR / "reviewed_classifications.csv").set_index("symbol")
    assert review.index.is_unique and review.reference.notna().all()
    assert actual.loc[review.index, "macro_sector"].equals(review.sector)
    assert actual.loc[review.index, "industry"].equals(review.industry)
    for sym in ["SIKA", "MAZDOCK", "PARAS"]:
        assert actual.at[sym, "macro_sector"] == "DEFENCE & AEROSPACE"
    assert actual.at["MDL", "industry"] == "Window Coverings & Blinds"
    assert actual.at["DHANLAXMI", "macro_sector"] != actual.at["DHANBANK", "macro_sector"]


def test_classification_mirrors():
    with sqlite3.connect(f"{DATABASE_PATH.as_uri()}?mode=ro", uri=True) as db:
        primary = pd.read_sql("SELECT symbol,macro_sector AS sector,industry FROM stocks WHERE active=1", db)
        master = pd.read_sql("SELECT symbol,sector,industry FROM stock_classification_master_v3", db)
        exposure = pd.read_sql("SELECT symbol,sector,industry FROM stock_industry_exposure_v3 WHERE exposure_weight=1", db)
    primary = primary.set_index("symbol")
    exported = pd.read_csv(DATA_DIR / "classification_v3.csv")
    weights = pd.read_csv(DATA_DIR / "stock_industry_exposure.csv")
    for table in [master, exported, exposure, weights[weights.exposure_weight.eq(1)]]:
        copy = table.set_index("symbol")
        assert copy.index.is_unique
        symbols = primary.index.intersection(copy.index)
        assert len(symbols)
        if table is master:
            assert len(symbols) == len(primary)
        pd.testing.assert_frame_equal(primary.loc[symbols], copy.loc[symbols, ["sector", "industry"]])
