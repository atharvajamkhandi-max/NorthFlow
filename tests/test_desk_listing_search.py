import sqlite3

import pandas as pd

from dashboard.components.signal_desk import listing_matches


def test_search_before_model_coverage():
    db=sqlite3.connect(":memory:")
    db.executescript("""
    CREATE TABLE daily_prices(date,symbol,series,close,volume);
    CREATE TABLE stocks(symbol,macro_sector,industry,basic_industry,sme_status);
    CREATE TABLE stock_metrics(date,symbol,avg_turnover_20d);
    INSERT INTO daily_prices VALUES('2026-12-29','CARLINDIA','EQ',505,5201936);
    """)
    names=pd.DataFrame([['CARLINDIA','Carlsberg India Limited','2026-12-24',False]],
                       columns=['symbol','company','listed','sme'])
    universe=dict(include_sme=True,classifications=(),min_turnover_lakhs=0,min_mcap_cr=0)
    def find(query,day='2026-12-29'):
        return listing_matches(db,day,names,query,universe,'All market caps')
    assert find('carlsberg').symbol.tolist()==['CARLINDIA']
    assert find('carlindia').company_name.tolist()==['Carlsberg India Limited']
    assert find('carlsberg','2026-12-23').empty
    assert find('carlsberg','2026-12-27').empty
    universe['classifications']=(('industry',('IT',)),)
    assert find('carlindia').empty
    db.close()
