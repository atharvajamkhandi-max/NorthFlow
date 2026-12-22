"""Materialize existing North Flow models for the selected closing session."""
import json
import pandas as pd

def publish_research(day, db, out, q, data):
    from dashboard.components.early_radar_shadow_service import get_cached_early_radar_scores
    from dashboard.components.hierarchy_service import get_aggregated_hierarchy_intelligence
    from analytics.screen_shadow import evaluate, scorecard
    groups, _ = get_aggregated_hierarchy_intelligence(day, "major_industry", None)
    radar = get_cached_early_radar_scores(day)
    radar = radar[radar.date.eq(pd.Timestamp(day))].sort_values("early_radar_score", ascending=False)
    scores = evaluate(day, data)
    from archive import publish_archive
    publish_archive(day,data,out,scores)
    records = lambda df: json.loads(df.to_json(orient="records", date_format="iso",double_precision=5))
    summary = {source:{str(n):records(scorecard(df,n).reset_index()) for n in (15,20)}
               for source,df in scores.groupby("source")}
    coverage = pd.read_sql_query("""SELECT date,count(*) as prices,
       (select count(*) from stock_metrics m where m.date=p.date) as metrics,
       (select count(*) from industry_metrics i where i.date=p.date) as industries
       FROM daily_prices p group by date order by date desc limit 10""", db)
    daily = pd.read_parquet(data/"radar_v1.parquet")
    from analytics.radar import FEATURES, outcomes
    history=daily[daily.date.le(pd.Timestamp(day)) & daily.symbol.isin(q.symbol)].copy()
    history.attrs["sessions"]=sorted(daily.loc[daily.date.le(pd.Timestamp(day)), "date"].unique())
    daily = history[history.date.eq(pd.Timestamp(day))].sort_values(["Ignition","Sector breadth %","Volume x"],ascending=False)
    liquid=history[history.Liquid].sort_values(["symbol","date"])
    changes=liquid[liquid.Stage.ne(liquid.groupby("symbol").Stage.shift())].groupby("symbol").tail(10).copy()
    changes["date"]=changes.date.dt.strftime("%Y-%m-%d")
    for n in [1,3,5,10,20]:
        sample=outcomes(history,n)
        ds=sorted(sample.date.unique())
        pool=sample[sample.Liquid & (sample.date<ds[-1-n]) & sample["Forward %"].notna()].dropna(subset=list(FEATURES)).copy() if len(ds)>n+1 else sample.iloc[:0].copy()
        pool["date"]=pool.date.dt.strftime("%Y-%m-%d")
        fields=["symbol","date","Setup","Risk","Forward %","Best close %","Worst close %",*FEATURES]
        pool[fields].to_json(out/f"matches{n}.json",orient="split",index=False,double_precision=6)
    
    rotation = pd.read_sql_query("""SELECT m.date,s.industry,avg(m.rs_20d) as x,avg(m.rs_5d) as y,count(*) as n
        FROM stock_metrics m JOIN stocks s ON m.symbol=s.symbol WHERE s.active=1 AND m.rs_20d IS NOT NULL
        AND m.rs_5d IS NOT NULL AND s.industry IS NOT NULL AND m.date<=?
        GROUP BY m.date,s.industry ORDER BY m.date""",db,params=[day])
    result = dict(day=day,scale=FEATURES,changes=records(changes[["symbol","date","Stage","Prior setup","Risk","Close","RSI"]]),groups=records(groups),radar=records(radar),scores=summary,days=records(coverage),
        signals=records(daily[['symbol','Stage','Setup','Prior setup','Hidden accumulation','Market divergence','Delivery accumulation','Ignition','Liquid','Risk','Impulse','Peers','Surges','industry','Delivery change pp',*FEATURES]]),
        rotation=records(rotation))
    (out/'research.json').write_text(json.dumps(result,separators=(',',':')))
    print("Research",len(groups),len(radar),len(daily),len(rotation))
