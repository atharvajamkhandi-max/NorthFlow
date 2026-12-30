"""Synchronize NSE listings after bhavcopy ingestion, before dashboard builds."""
import csv
import re
import sqlite3
from datetime import date
from pathlib import Path

import requests

DATA = Path(__file__).resolve().parents[1] / "data"
# Representative mappings only for sufficiently narrow provider categories.
RULES = {
    "Aerospace & Defense": "TONBO", "Beverages: Alcoholic": "CARLINDIA",
    "Chemicals: Agricultural": "CRYSTALCP", "Chemicals: Specialty": "PRASOLCHEM",
    "Coal": "MAHACOAL", "Construction Materials": "VNL",
    "Advertising/Marketing Services": "BRIGHTOUTD", "Apparel/Footwear Retail": "PERNIASPOP",
    "Apparel/Footwear": "FASCINATE", "Hospital/Nursing Management": "ABH",
    "Home Furnishings": "HARITIND", "Information Technology Services": "SRIT",
    "Industrial Machinery": "MAXENGS", "Medical Specialties": "SMT",
    "Metal Fabrication": "ZETWERK", "Oil & Gas Pipelines": "GSPLTRANS",
    "Packaged Software": "MOBILISE", "Personnel Services": "COREIN",
    "Pharmaceuticals: Major": "ENCUBE", "Pharmaceuticals: Generic": "ENCUBE",
    "Pulp & Paper": "SILLVERTON", "Trucking": "POOJALOGIS",
    "Wireless Telecommunications": "JPL", "Food: Specialty/Candy": "PAPADMALJI",
    "Engineering & Construction": "LCCPROJECT", "Telecommunications Equipment": "AIRPRO",
    "Electronic Equipment/Instruments": "TEMPSENS", "Electronics/Appliance Stores": "SSRETAIL",
}


def industries(symbols):
    if not symbols:
        return {}
    try:
        response = requests.post("https://scanner.tradingview.com/india/scan",
            json={"symbols": {"tickers": ["NSE:" + s for s in symbols]}, "columns": ["industry"]},
            timeout=15)
        response.raise_for_status()
        return {r["s"][4:]: r["d"][0] for r in response.json()["data"]
                if r["s"].startswith("NSE:") and r["d"]}
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError) as exc:
        print("::warning::Industry service unavailable", type(exc).__name__)
        return {}


def read(name):
    with (DATA / name).open(encoding="utf8") as stream:
        return {r["symbol"]: r for r in csv.DictReader(stream)}


def sync(db, listings, lookup=industries):
    mappings = read("ipo_mappings.csv")
    day = db.execute("SELECT max(date) FROM daily_prices").fetchone()[0]
    if not day:
        raise ValueError("Missing market date")
    pairs = {(s, i): (sid, iid) for s, i, sid, iid in db.execute(
        "SELECT sector,industry,sector_id,industry_id FROM stock_classification_master_v3")}
    existing = dict(db.execute("SELECT symbol,sector FROM stock_classification_master_v3"))
    prices = dict(db.execute("SELECT symbol,series FROM daily_prices ORDER BY date"))
    pending = [s for s,r in listings.items() if r["listed"] <= day and s in prices
               and existing.get(s) in (None, "", "UNCLASSIFIED")
               and (s in mappings or (date.fromisoformat(day)-date.fromisoformat(r["listed"])).days <= 365)]
    labels = lookup([s for s in pending if s not in mappings])
    unresolved = []
    now = date.today().isoformat()
    with db:
        for s in pending:
            row = listings[s]
            name = row["company"]
            ref = mappings.get(s) or mappings.get(RULES.get(labels.get(s)))
            if not ref or (s in mappings and ref["company"] != name):
                unresolved.append(s)
                continue
            sector, industry = ref["sector"], ref["industry"]
            sid, iid = pairs[sector, industry]
            sid = sid or "SEC_" + re.sub("[^A-Z0-9]+","_",sector.upper()).strip("_")
            iid = iid or "IND_" + re.sub("[^A-Z0-9]+","_",industry.upper()).strip("_")
            source = "IPO_MAPPING" if s in mappings else "IPO_PROVIDER"
            label = labels.get(s) or ref["provider_industry"] or "company name"
            note = f"{name} | {label} | https://www.tradingview.com/symbols/NSE-{s}/"
            old = db.execute("SELECT macro_sector,industry FROM stocks WHERE symbol=?", (s,)).fetchone()
            if old and old[0] not in (None,"","UNKNOWN","Diversified","UNCLASSIFIED") and old != (sector,industry):
                unresolved.append(s)
                continue
            if db.execute("SELECT 1 FROM stock_industry_exposure_v3 WHERE symbol=? AND (exposure_weight!=1 OR industry!=?)",(s,industry)).fetchone():
                unresolved.append(s)
                continue
            # Catalog membership does not grant admission to the frozen model universe.
            db.execute("""INSERT INTO stocks(symbol,company_name,series,macro_sector,industry,basic_industry,sme_status,last_updated,active)
              VALUES(?,?,?,?,?,?,?,?,0) ON CONFLICT(symbol) DO UPDATE SET macro_sector=excluded.macro_sector,
              industry=excluded.industry,basic_industry=excluded.basic_industry,last_updated=excluded.last_updated""",
              (s,name,prices[s],sector,industry,industry,"SME" if row["sme"]=="True" else "NON_SME",now))
            if s not in existing:
                db.execute("""INSERT INTO stock_classification_master_v3
              (symbol,company_name,sector,sector_id,industry,industry_id,industry_exposure_weight,sector_exposure_weight,
              classification_confidence,classification_source,classification_rationale,primary_business,effective_from,last_verified)
              VALUES(?,?,?,?,?,?,1,1,'MEDIUM',?,?,?,?,?)""",
                  (s,name,sector,sid,industry,iid,source,note,industry,row["listed"],now))
            else:
                db.execute("""UPDATE stock_classification_master_v3 SET sector=?,sector_id=?,industry=?,industry_id=?,
                  industry_exposure_weight=1,sector_exposure_weight=1,classification_confidence='MEDIUM',
                  classification_source=?,classification_rationale=?,primary_business=?,last_verified=? WHERE symbol=?""",
                  (sector,sid,industry,iid,source,note,industry,now,s))
            db.execute("""INSERT OR IGNORE INTO stock_industry_exposure_v3
              (symbol,industry,sector,exposure_weight,evidence_source,evidence_date,confidence,rationale)
              VALUES(?,?,?,1,?,?,'MEDIUM',?)""",(s,industry,sector,source,now,note))
            db.execute("""INSERT INTO company_multi_industry_classification
              (symbol,company_name,macro_sector,niche_subsector,business_segment,segment_tag,is_core_revenue,segment_description)
              SELECT ?,?,?,?,?,'PRIMARY',1,? WHERE NOT EXISTS
              (SELECT 1 FROM company_multi_industry_classification WHERE symbol=? AND segment_tag='PRIMARY')""",
              (s,name,sector,industry,industry,note,s))
    print("Listings classified",len(pending)-len(unresolved))
    if unresolved:
        print("::warning::Pending industry review or retry", ", ".join(unresolved))
    return unresolved



def export(db):
    """Append missing IPO rows to the tracked mirrors, preserving historical records."""
    for filename, table in [
        ("classification_v3", "stock_classification_master_v3"),
        ("stock_industry_exposure", "stock_industry_exposure_v3"),
        ("company_multi_industry_classification", "company_multi_industry_classification"),
    ]:
        path = DATA / (filename + ".csv")
        with path.open(encoding="utf8") as stream:
            reader = csv.reader(stream)
            fields = next(reader)
            seen = {row[0] for row in reader if row}
        query = f"""SELECT {','.join(fields)} FROM {table} WHERE symbol IN
            (SELECT symbol FROM stock_classification_master_v3
             WHERE classification_source IN ('IPO_MAPPING','IPO_PROVIDER')) ORDER BY symbol"""
        with path.open("a", encoding="utf8", newline="") as stream:
            writer = csv.writer(stream,lineterminator="\n")
            writer.writerows(r for r in db.execute(query) if r[0] not in seen)


if __name__ == "__main__":
    with sqlite3.connect(DATA / "market_flow.db") as db:
        sync(db,read("nse_listings.csv"))
        export(db)
