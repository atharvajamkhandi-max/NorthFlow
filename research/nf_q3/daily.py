"""Daily path for the isolated private runner. All mutations use a disposable checkout."""

import json, os, sys, shutil, sqlite3, subprocess, tempfile
from pathlib import Path
from contextlib import closing
from datetime import date
from .control import (
    now,
    ROOT,
    STATUS,
    INBOX,
    read,
    write,
    sha,
    checkpoint,
    expected,
    following,
    receive,
    persist,
    Waiting,
    status_error,
)
from .intake import VerifiedClose
from research.nf_q2.pipeline import process, VERSION, exclusive
from research.nf_q2.handoff import attach
from research.nf_q2.schedule import manifest, stage
from pipeline.daily_runner import DailyPipelineRunner
from database.db import Database
from scripts.archive_technical_closes import update_archive

APP = Path("northflow2")
DATA = Path("data")
DB = DATA / "market_flow.db"
OUTPUT = APP / "public/data"
FILES = [
    "market_flow.db",
    "quality_scan.parquet",
    "radar_v1.parquet",
    "suggestions.parquet",
    "overview_indices.csv",
    "archived_closes.parquet",
    "behaviour.json",
    "behaviour_patterns.parquet",
    "nse_listings.csv",
    "watch_history",
]


def launch(*cmd, cwd=None):
    # The analytics subprocesses have no provider or deployment credentials.
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(
            (
                "NF_",
                "GH_",
                "CLOUDFLARE_",
                "GITHUB_TOKEN",
                "OPENAI_",
                "ANTHROPIC_",
                "GEMINI_",
            )
        )
    }
    subprocess.run(cmd, cwd=cwd, check=True, env=env)


def trim(db, day):
    with closing(sqlite3.connect(db)) as c:
        days = [
            r[0]
            for r in c.execute(
                "SELECT DISTINCT date FROM daily_prices ORDER BY date DESC"
            )
        ]
        if (
            not days
            or days[0] != day
            or c.execute("pragma quick_check").fetchone()[0] != "ok"
        ):
            raise ValueError("Database checkpoint rejected")
        for table in ["daily_prices", "stock_metrics", "industry_metrics"]:
            count = c.execute(
                f"select count(*) from {table} where date=?", (day,)
            ).fetchone()[0]
            if count < (20 if table == "industry_metrics" else 2000):
                raise ValueError("Insufficient " + table)
            if len(days) > 35:
                c.execute(f"DELETE FROM {table} WHERE date<?", (days[34],))
        c.commit()
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        if db.stat().st_size > 85 * 1024**2:
            c.execute("VACUUM")
        if (
            c.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0] != 0
            or db.stat().st_size > 95 * 1024**2
        ):
            raise ValueError("Database storage check failed")


def restore():
    src = ROOT / "rolling"
    if read(STATUS).get("sealed") and not src.exists():
        raise ValueError("Missing private checkpoint")
    if src.exists():
        shutil.copytree(src, DATA, dirs_exist_ok=True)
        old = read(STATUS).get("sealed")
        if not old or sha(DB.read_bytes()) != read(
            ROOT / "journal/receipts" / (old + ".json")
        ).get("database"):
            raise ValueError("Rolling database digest mismatch")
    for suffix in ("-wal", "-shm"):
        if Path(str(DB) + suffix).exists():
            raise ValueError("Use a clean ephemeral checkout")


def calculate(s):
    day = s["session"]
    folder = INBOX / day
    checkpoint(s, "validation")
    provider = VerifiedClose(folder, DB, day)
    checkpoint(s, "database", validation="passed")
    provider.update_master(DB, DATA)
    result = DailyPipelineRunner(db=Database(DB), provider=provider).run_checkpoint(
        target_date=day
    )
    if result["status"] != "SUCCESS" or result["records_processed"] != len(
        provider.prices
    ):
        raise ValueError("Unexpected ingestion result")
    update_archive(DATA.resolve())
    trim(DB, day)
    checkpoint(s, "analytics", database="updated")
    for task in [
        ("dashboard.components.scan_cache",),
        ("analytics.watch_performance",),
        ("analytics.behaviour",),
        ("analytics.radar",),
        ("analytics.screen_shadow", "--record"),
    ]:
        launch(sys.executable, "-m", *task)
    if (
        read(DATA / "watch_history/live.json").get("day") != day
        or read(DATA / "behaviour.json").get("day") != day
    ):
        raise ValueError("Watch or behaviour stale")
    checkpoint(s, "history", analytics="calculated")


def verify_feed(m, b, day):
    if m["day"] != day or b["day"] != day or b["model"] != VERSION or b["replay"]:
        raise ValueError("Unverified release")
    if (
        any(m["tracking"][k]["day"] != day for k in ("live", "behaviour"))
        or not m["tomorrow"]
    ):
        raise ValueError("Stale watch data")
    by_symbol = {r["symbol"]: r for r in m["rows"]}
    if not any(r.get("stock_strength_score") is not None for r in m["rows"]):
        raise ValueError("Missing canonical scoring")
    for model in ("continuation", "discovery"):
        rows = [r for r in b["picks"] if r["model"] == model]
        if [r["rank"] for r in rows] != list(
            range(1, min(5, b["candidates"]) + 1)
        ) or len({r["symbol"] for r in rows}) != len(rows):
            raise ValueError("Invalid rank")
        for r in rows:
            if (
                r["day"] != day
                or abs(by_symbol[r["symbol"]]["close"] - r["price"]) > 0.006
                or "id" in r
            ):
                raise ValueError("Recommendation mismatch")
    if len({r["symbol"] for r in b["picks"]}) != b["health"]["distinct"]:
        raise ValueError("Combined count mismatch")


def export(s, reuse):
    day = s["session"]
    launch(sys.executable, str(APP / "publish.py"))
    m = read(OUTPUT / "market.json")
    ledger = ROOT / VERSION
    if reuse:
        payload = (ledger / day / "q2.json").read_bytes()
        record = read(ledger / day / "signals.json")
        if (
            sha(payload) != record["viewSHA"]
            or sha((OUTPUT / "market.json").read_bytes())
            != read(ROOT / "journal/receipts" / (day + ".json"))["market"]
        ):
            raise ValueError("Release changed on recovery")
    else:
        with tempfile.TemporaryDirectory() as folder:
            bundle = Path(folder)
            (bundle / "data").mkdir()
            shutil.copyfile(DB, bundle / "market_flow.db")
            shutil.copyfile(OUTPUT / "market.json", bundle / "data/market.json")
            from .intake import listed_issuers
            folder = INBOX / day
            write(bundle / "resolved.json", listed_issuers(folder, read(folder / "evidence.json")))
            attach(bundle, bundle / "resolved.json")
            shutil.copyfile(bundle / "data/integrity.json", OUTPUT / "integrity.json")
        payload = process(ledger, OUTPUT, DB, day)
    s["market"] = sha((OUTPUT / "market.json").read_bytes())
    feed = json.loads(payload)
    verify_feed(m, feed, day)
    receipts = {p.stem for p in (ROOT / "published").glob("*.json")}
    for row in feed["history"]:
        row["published"] = row["day"] in receipts
    feed["historyType"] = "Verified delivery records and labeled reconstructions"
    assemble(s, feed)
    return m


def assemble(s, feed):
    day = s["session"]
    analysis = s.get("mode") == "analysis"
    checkpoint(s, "build", history="withheld" if analysis else "sealed")
    # Stage only the existing approved public asset types. No provider evidence leaves the runner.
    with tempfile.TemporaryDirectory(dir=APP) as tmp:
        source = Path(tmp)
        OUTPUT.rename(source / "data")
        stage(
            source,
            OUTPUT,
            json.dumps(feed, allow_nan=False, separators=(",", ":")).encode(),
        )
    (APP / "dist").mkdir(exist_ok=True)
    if day != s["expected"]:
        with tempfile.TemporaryDirectory(dir=APP) as tmp:
            OUTPUT.rename(APP / "dist/data")
            launch("node", "validate.mjs", cwd=APP)
            (APP / "dist/data").rename(Path(tmp) / "data")
    else:
        calendar = []
        nxt = day
        from .control import close_time
        from datetime import timedelta

        for _ in range(10):
            try:
                nxt = following(nxt)
                calendar.append(
                    [
                        nxt,
                        (
                            close_time(date.fromisoformat(nxt)) + timedelta(minutes=30)
                        ).isoformat(),
                    ]
                )
            except ValueError:
                break
        write(
            OUTPUT / "freshness.json",
            dict(day=day, built=feed["created"], model=VERSION, calendar=calendar, mode="analysis" if analysis else "enhanced"),
        )
        launch("npm", "ci", "--ignore-scripts", cwd=APP)
        launch("npm", "run", "build", "--", "--mode", "quant", cwd=APP)
        launch("node", "validate.mjs", cwd=APP)
        release = manifest(APP / "dist")
        if release["day"] != day or expected(now()) != day:
            raise ValueError("Release overtaken by another close")
        write(Path("candidate.json"), release)
        write(ROOT / "versions" / day / (release["release"] + ".json"), release)


def save(s):
    day = s["session"]
    source = ROOT / "source" / day
    if source.exists():
        raise ValueError("Refusing to replace original")
    shutil.copytree(INBOX / day, source)
    paths = FILES + [
        "chart_history/" + day[:4] + ".parquet",
        date.fromisoformat(day).strftime("mcap%d%m%Y.csv"),
    ]
    for name in paths:
        src = DATA / name
        dest = ROOT / "rolling" / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        if src.is_dir():
            shutil.copytree(src, dest, dirs_exist_ok=True)
        else:
            shutil.copyfile(src, dest)
    write(
        source / "receipt.json",
        dict(
            bhav=sha((source / "bhav.csv").read_bytes()),
            market=(
                sha((OUTPUT / "market.json").read_bytes())
                if OUTPUT.exists()
                else s["market"]
            ),
            database=sha(DB.read_bytes()),
            classification="recovered" if day != s["expected"] else "candidate",
        ),
    )
    write(ROOT / "journal/receipts" / (day + ".json"), read(source / "receipt.json"))
    checkpoint(
        s,
        "publication",
        sealed=day,
        build="passed",
        publication="reconstructed" if day != s["expected"] else "pending",
    )
    persist(
        ["journal", "rolling", "source/" + day, VERSION + "/" + day]
        + (["versions"] if day == s["expected"] else [])
    )


def analysis_build(s):
    from .bridge import prepare, receipt
    src = Path("../snapshot")
    db = Path("../upstream/data/market_flow.db")
    day = s["session"]
    checkpoint(s, "validation")
    feed = prepare(src, db, OUTPUT, s)
    payload = json.dumps(feed, allow_nan=False, sort_keys=True).encode()
    proof = receipt(src, db, s, payload)
    path = ROOT / "journal/receipts" / (day + ".json")
    if path.exists() and read(path) != proof:
        raise ValueError("Analysis snapshot changed on retry")
    checkpoint(s, "analytics", validation="passed", database="verified upstream", analytics="aggregate")
    assemble(s, feed)
    write(path, proof)
    checkpoint(s, "publication", sealed=day, build="passed",
               publication="pending" if day == s["expected"] else "historical only")
    persist(["journal"] + (["versions"] if day == s["expected"] else []))


def build(s):
    if s.get("mode") == "analysis":
        return analysis_build(s)
    restore()
    while True:
        day = s["session"]
        reuse = s["sealed"] == day
        if not reuse:
            calculate(s)
        export(s, reuse)
        if not reuse:
            save(s)
        else:
            checkpoint(s, "publication", build="passed")
            persist(["journal", "versions"])
        if day == s["expected"]:
            return
        checkpoint(
            s,
            "acquisition",
            session=following(day),
            acquisition="pending",
            validation="pending",
            database="pending",
            analytics="pending",
            history="pending",
            build="pending",
            publication="pending",
            retries=0,
        )
        receive(s["session"], s)


def record(s, doc, version):
    if (
        s["stage"] != "publication"
        or doc["day"] != s["expected"]
        or s["sealed"] != doc["day"]
        or not version
    ):
        raise ValueError("Unverified deployment")
    receipt = ROOT / "published" / (doc["day"] + ".json")
    if receipt.exists() and (read(receipt)["release"] != doc["release"]
                              or read(receipt)["version"] != version):
        raise ValueError("Conflicting deployment")
    if not receipt.exists():
        write(receipt, dict(doc, version=version, published=now().isoformat()))
    checkpoint(
        s,
        "complete",
        publication="success",
        published=doc["day"],
        lastSuccess=read(receipt)["published"],
        version=version,
        failure=None,
    )
    persist(["journal", "published"])


if __name__ == "__main__":
    with exclusive(ROOT / "writer"):
        s = read(STATUS)
        try:
            if sys.argv[1] == "build":
                build(s)
                with open(os.environ["GITHUB_OUTPUT"], "a") as out:
                    print("deploy=" + ("yes" if s["session"] == s["expected"] else "no"), file=out)
            elif sys.argv[1] == "record":
                doc = read(Path("candidate.json"))
                if doc != manifest(APP / "dist"):
                    raise ValueError("Changed site")
                record(s, doc, os.environ["DEPLOY_VERSION"])
        except Waiting as e:
            checkpoint(
                s, s["stage"], failure="Pending " + str(e), **{s["stage"]: "waiting"}
            )
        except Exception as e:
            status_error(s, e)
            raise
