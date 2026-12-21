"""Apply reviewed changes only to known source pairs. Keep secondary segments intact."""
import csv
import io
import re
import sqlite3
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
DATE = "2026-12-21"


def code(prefix, value):
    return prefix + re.sub("[^A-Z0-9]+", "_", value.upper()).strip("_")


def apply(conn):
    with (DATA / "reviewed_classifications.csv").open(encoding="utf8") as stream:
        changes = list(csv.DictReader(stream))
    assert len({r["symbol"] for r in changes}) == len(changes)
    with conn:
        for row in changes:
            symbol, name = row["symbol"], row["company_name"]
            sector, industry = row["sector"], row["industry"]
            before = row["previous_sector"], row["previous_industry"]
            old = conn.execute("SELECT macro_sector,industry FROM stocks WHERE symbol=?", (symbol,)).fetchone()
            if old not in (before, (sector, industry)):
                raise ValueError(f"Review conflict for {symbol}: {old}")
            confidence = row["confidence"]
            evidence = row["reference"]
            note = f"{name} - {industry}. Classification review: {evidence}"
            conn.execute("""UPDATE stocks SET company_name=?,macro_sector=?,industry=?,basic_industry=?
                            WHERE symbol=?""", (name, sector, industry, industry, symbol))
            cursor = conn.execute("""UPDATE stock_classification_master_v3 SET company_name=?,sector=?,
                sector_id=?,industry=?,industry_id=?,classification_confidence=?,classification_source=?,
                classification_rationale=?,primary_business=?,business_description=?,last_verified=?
                WHERE symbol=?""", (name, sector, code("SEC_",sector), industry, code("IND_",industry),
                confidence, "BUSINESS_REVIEW", note, industry, note, DATE, symbol))
            if cursor.rowcount != 1:
                raise ValueError(symbol)
            cursor = conn.execute("""UPDATE stock_industry_exposure_v3 SET sector=?,industry=?,
                evidence_source=?,evidence_date=?,confidence=?,rationale=? WHERE symbol=? AND exposure_weight=1""",
                (sector,industry,evidence,DATE,confidence,note,symbol))
            if cursor.rowcount != 1:
                raise ValueError(f"Multi-exposure review required for {symbol}")
            conn.execute("""UPDATE company_multi_industry_classification SET company_name=?,macro_sector=?,
                niche_subsector=?,business_segment=?,segment_description=? WHERE symbol=? AND segment_tag='PRIMARY'
                AND NOT (symbol='BHEL' AND business_segment='Power Generation Sector')""",
                (name,sector,industry,industry,note,symbol))
        # Older sector patches changed the primary tables but left stale 100% exposures.
        stale = conn.execute("""SELECT s.symbol,s.company_name,s.macro_sector,s.industry
            FROM stocks s JOIN stock_industry_exposure_v3 e USING(symbol)
            JOIN stock_classification_master_v3 m USING(symbol)
            WHERE s.active=1 AND e.exposure_weight=1 AND s.industry=m.industry
            AND s.macro_sector=m.sector AND (s.industry!=e.industry OR s.macro_sector!=e.sector)
            AND (SELECT count(*) FROM stock_industry_exposure_v3 x WHERE x.symbol=s.symbol)=1""").fetchall()
        for symbol,name,sector,industry in stale:
            note = f"{name} - {industry}. Aligned with primary classification."
            conn.execute("""UPDATE stock_industry_exposure_v3 SET sector=?,industry=?,
                evidence_source='PRIMARY_SYNC',evidence_date=?,confidence='MEDIUM',rationale=?
                WHERE symbol=?""", (sector,industry,DATE,note,symbol))
            conn.execute("""UPDATE stock_classification_master_v3 SET sector_id=?,industry_id=?,
                classification_source='PRIMARY_SYNC', classification_confidence='MEDIUM',
                classification_rationale=?,primary_business=?,business_description=?
                WHERE symbol=? AND classification_source='COMPANY_NAME_AND_SECURITY_MASTER'""",
                (code('SEC_', sector),code('IND_',industry),note,industry,note,symbol))
    return {row["symbol"] for row in changes}, {r[0] for r in stale}


def sync_csv(conn, symbols, stale):
    for filename, table in [("classification_v3","stock_classification_master_v3"),
                            ("stock_industry_exposure","stock_industry_exposure_v3"),
                            ("company_multi_industry_classification","company_multi_industry_classification")]:
        path = DATA / (filename+".csv")
        original = path.read_text(encoding="utf8")
        lines = original.splitlines(keepends=True)
        if filename == "classification_v3":
            for item in csv.DictReader(lines):
                active = conn.execute("SELECT macro_sector,industry FROM stocks WHERE active=1 AND symbol=?",
                                      (item["symbol"],)).fetchone()
                if active and active != (item["sector"],item["industry"]):
                    stale.add(item["symbol"])
        header = next(csv.reader([lines[0]]))
        out = io.StringIO()
        writer = csv.writer(out,lineterminator="\n")
        for line in lines:
            sym = line.split(",",1)[0]
            if sym not in symbols and (sym not in stale or filename.startswith("company")):
                out.write(line)
                continue
            if filename.startswith("company"):
                record = dict(zip(header,next(csv.reader([line]))))
                if record["segment_tag"]!="PRIMARY" or (sym=="BHEL" and record["business_segment"]=="Power Generation Sector"):
                    out.write(line)
                    continue
            query = "SELECT " + ",".join(header) + " FROM " + table + " WHERE symbol=?"
            if filename.startswith("company"):
                query += " AND segment_tag='PRIMARY' ORDER BY id"
            writer.writerow(conn.execute(query,(sym,)).fetchone())
        path.write_text(out.getvalue(),encoding="utf8",newline="")


if __name__ == "__main__":
    db = sqlite3.connect(DATA / "market_flow.db")
    try:
        sync_csv(db, *apply(db))
    finally:
        db.close()
