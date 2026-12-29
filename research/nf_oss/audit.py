"""Read only source databases. Exercise the real recorder in a private scratch DB."""
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
import gc, tempfile
import sqlite3
import json
import numpy as np
import pandas as pd
from config.model_v3_2_frozen import FROZEN_INDUSTRY_FACTOR_WEIGHTS as W

HERE = Path(__file__).parent
FIELDS = ['above_50ema','rs_20d','above_20ema','volume_ratio','return_5d']


def rating(x):
    """Mirror the frozen service without its placeholder data or date fallback."""
    s = (100*W['breadth_50']*x.above_50ema +
         W['relative_strength_20d']*((x.rs_20d+15)/30*100).clip(0,100) +
         W['breadth_20']*100*x.above_20ema +
         W['volume_strength']*(x.volume_ratio/2*100).clip(0,100)).clip(0,100).round(1)
    s = s.where(np.isfinite(x[FIELDS]).all(axis=1))
    a = np.select([(s>=70)&(x.rs_20d>3), (s>=55)&(x.rs_20d>0),
                   (s>=45)&(x.return_5d>2), s>=40, (s<30)&(x.rs_20d < -3), s<40],
                  ['STRONG BUY','BUY','WATCH','NEUTRAL','AVOID','REDUCE'], default='Unknown')
    return x.assign(score=s, rating=a)


def read_db(name):
    return sqlite3.connect((Path('data')/name).resolve().as_uri()+'?mode=ro&immutable=1', uri=True)


def diagnose():
    from storage.decision_ledger import DecisionLedger
    from dashboard.components import v3_intelligence_loader as old
    from analytics import canonical_v3_2_service as current
    from pipeline import record_daily_decisions as recorder
    with closing(read_db('decision_ledger.db')) as ledger:
        sample = pd.concat([pd.read_sql("""SELECT * FROM historical_decision_ledger
            WHERE entity_type='STOCK' AND trade_date=? ORDER BY entity_id LIMIT 32""",
            ledger,params=[day]) for day in ('2024-10-18','2025-06-02','2026-08-24')])
        assert len(sample)==96
        for r in sample.itertuples():
            assert r.score==0 and DecisionLedger.compute_row_hash(
                r.trade_date,'STOCK',r.entity_id,r.model_version,r.score,r.rating_action
            ).lower()==r.row_hash.lower()
        totals = dict(ledger.execute("""select rating_action,count(*) from historical_decision_ledger
                          where entity_type='STOCK' and score=0 group by rating_action"""))
    with closing(read_db('market_flow.db')) as db, closing(sqlite3.connect(':memory:')) as tmp:
        db.backup(tmp)
        day=tmp.execute('select max(date) from stock_metrics').fetchone()[0]
        class Source:
            def get_connection(self):
                return tmp
        query = """select m.* from stock_metrics m join stocks s using(symbol)
                   where s.active=1 and m.date=? and m.close>0"""
        raw = pd.read_sql(query,tmp,params=[day])
        good = rating(raw.dropna(subset=FIELDS)).set_index('symbol')
        with patch.object(current,'Database',Source):
            canon = current.get_canonical_stock_quant_score(day).set_index('symbol').loc[good.index]
        assert np.allclose(good.score,canon.stock_strength_score)
        assert (good.rating==canon.final_action).all()
        with patch.object(old,'Database',Source):
            loader = old.get_v3_date_intelligence.__wrapped__
            _,_,before,meta = loader(day)
            assert meta['date']==day
            tmp.execute("UPDATE stock_metrics SET leadership_score=0 WHERE date=?",(day,))
            sec,sub,zero,meta = loader(day)
        assert zero.stock_strength_score.eq(0).all()
        assert (zero.stock_action == np.where(zero.market_rs_20d<=-5,'REDUCE','AVOID')).all()
        chosen = before[before.stock_action.isin(['BUY','STRONG BUY'])].head(12)
        assert len(chosen)==12
        def roundtrip(path, subset):
            store=DecisionLedger(path)
            with patch.object(recorder,'get_v3_date_intelligence',return_value=(
                    sec.iloc[:0],sub.iloc[:0],subset,meta)), patch.object(
                    recorder,'get_cached_early_radar_scores',return_value=pd.DataFrame()):
                assert recorder.record_daily_decisions_for_date(day,store)['total_inserted']==12
                assert recorder.record_daily_decisions_for_date(day,store)['total_inserted']==0
            with closing(sqlite3.connect(path)) as conn:
                saved=pd.read_sql('select * from historical_decision_ledger',conn).set_index('entity_id').loc[subset.symbol]
            assert np.allclose(saved.score,subset.stock_strength_score)
            assert (saved.rating_action.values==subset.stock_action.values).all()
        with tempfile.TemporaryDirectory() as td:
            roundtrip(Path(td)/'actual.db',chosen)
            roundtrip(Path(td)/'zero.db',zero[zero.symbol.isin(chosen.symbol)])
            gc.collect()
        return dict(checkedHashes=len(sample),zeroStockRows=totals,day=day,active=len(raw),
                    zeroLeadership=int(raw.leadership_score.eq(0).sum()), canonicalParity=len(good),
                    canonicalActions=good.rating.value_counts().to_dict(),
                    actualActions=before.stock_action.value_counts().to_dict(),
                    placeholderActions=zero.stock_action.value_counts().to_dict(),roundTripPerArm=12)


if __name__=='__main__':
    print(json.dumps(diagnose(),indent=2))

