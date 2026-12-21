import pandas as pd
from analytics.custom_scan import evaluate
from dashboard.components.custom_builder import custom_universe
from dashboard.components.early_radar_shadow_service import industry_stocks


def test_new_listing_no_master_no_200_bars():
    meta=pd.DataFrame({"Active":[1,None,None,None,0],"Company":[None]*5,"Sector":[None]*5},
                      index=["OLD","IPO","SME","FUTURE","OFF"])
    listings=pd.DataFrame({"listed":pd.to_datetime(["2020-01-01","2026-12-16","2026-12-18","2026-12-22","2026-12-19"]),
                           "company":meta.index,"sme":[False,False,True,False,False]},index=meta.index)
    ctx={"eligible_symbols":{"OLD"},"include_sme":False}
    day="2026-12-21"
    def scan(**filters):
        return custom_universe(meta,listings,day,{**ctx,**filters},lambda _:pd.Series({"IPO":1500}))
    spec=dict(join="ALL",sector="",groups=[dict(mode="ALL",rules=[dict(
        a={"field":"Listing age (days)"},op="<=",b={"field":"Number","value":365},factor=1)])])
    result,_=evaluate(spec,scan(),None)
    assert list(result.index)==["IPO"]
    assert result.at["IPO","Listing age (days)"]==5
    assert "SME" in scan(include_sme=True).index
    assert "IPO" not in scan(min_mcap_cr=2000).index
    assert "IPO" not in scan(classifications=[("industry",("Textiles",))]).index


def test_radar_drilldown_is_scoped():
    from database.db import Database
    day=Database().get_existing_price_dates()[-1]
    stocks=industry_stocks(day,"Aerospace Components & Maintenance",{"SIKA","MAZDOCK"})
    assert set(stocks.symbol)<= {"SIKA"}
    assert industry_stocks(day,"Aerospace Components & Maintenance",set()).empty
