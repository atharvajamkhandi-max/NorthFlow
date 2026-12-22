"""Read-only analytics exports. Split compressed files by entity for on-demand loading."""
from contextlib import closing
import gzip
import json
import sqlite3

import pandas as pd


def pack(out, name, frame):
    raw = frame.to_json(orient="split", index=False, date_format="iso", double_precision=12)
    (out / f"{name}.bin").write_bytes(gzip.compress(raw.encode(),compresslevel=4,mtime=0))


def publish_archive(day, data, out, scores):
    with closing(sqlite3.connect((data/"decision_ledger.db").as_uri()+"?mode=ro&immutable=1",uri=True)) as db:
        entities = pd.read_sql_query("select * from dim_entities order by entity_key", db)
        total = 0
        for bucket in sorted(set(entities.entity_key // 128)):
            frame = pd.read_sql_query("""select d.*, v.version_name from fact_historical_decisions d
            join dim_model_versions v using(model_key)
            where entity_key between ? and ? and trade_date<=? order by entity_key,trade_date""",
            db,params=(int(bucket)*128,int(bucket)*128+127,day))
            total += len(frame)
            pack(out, f"ledger-{bucket}", frame.drop(columns=["row_hash","model_key"]))
        first,last,count = db.execute("select min(trade_date), max(trade_date),count(*) from fact_historical_decisions where trade_date<=?",(day,)).fetchone()
        assert total == count
    root=data.parent/"research/live_forward"
    pred=pd.read_csv(root/"ledger/live_predictions.csv")
    mat=pd.read_csv(root/"maturation/live_maturation.csv")
    assert pred.prediction_date.max()<=day
    pack(out,"predictions",pred.drop(columns=["source_timestamps","feature_hash","prediction_hash"]))
    pack(out,"matured",mat)
    def read(name):
        return json.loads((root/name).read_text(encoding="utf8"))
    meta=dict(day=day,first=first,last=last,total=total,forward=pred.prediction_date.max(),
              entities=json.loads(entities.to_json(orient="records")),
              score=read("scorecards/cumulative_live_scorecard.json"),
              gate=read("promotion_gate/promotion_status.json"))
    (out/"archive.json").write_text(json.dumps(meta),encoding="utf8")
    pack(out,"signals",scores[["source","theme","screen","date","symbol","close","peak15","status15","peak20","status20"]])
    (out/"filter_replay.csv").write_bytes((data/"filter_replay.csv").read_bytes())
    print("Ledger",total,first,last,"forward",len(pred),"signals",len(scores))
