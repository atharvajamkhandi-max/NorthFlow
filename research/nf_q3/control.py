"""Cold path runs with Python standard library only. Keep status in private Git."""

import re
import json, os, sys, tempfile, subprocess, hashlib
from pathlib import Path
from datetime import date, datetime, time, timedelta
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from .calendar import IST, SPECIAL, trading, following

ROOT = Path("private")
STATUS = ROOT / "journal/status.json"
INBOX = Path("incoming")


def now():
    return datetime.now(IST)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(p):
    return json.loads(p.read_bytes()) if p.exists() else {}


def write(p, obj):
    p.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
        f.write(
            obj
            if isinstance(obj, bytes)
            else json.dumps(obj, sort_keys=True, allow_nan=False).encode()
        )
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, p)


def close_time(d):
    special = json.loads(os.getenv("NF_SPECIAL_CLOSES", "{}"))
    if str(d) in SPECIAL and str(d) not in special:
        raise ValueError("Missing official special close for " + str(d))
    return datetime.combine(d, time.fromisoformat(special.get(str(d), "15:30")), IST)


def expected(at):
    at = at.astimezone(IST)
    d = at.date()
    while not trading(d) or at < close_time(d) + timedelta(minutes=30):
        d -= timedelta(days=1)
    return str(d)


def plan(prev, at, seed):
    target = expected(at)
    if prev.get("stage") == "complete" and (
        not prev.get("version") or prev.get("published") != prev.get("sealed")
    ):
        raise ValueError("Publication receipt missing")
    if prev.get("published", "") > target:
        raise ValueError("Publication ahead of calendar")
    if prev.get("published") == target:
        return None
    last = prev.get("sealed") or seed
    if not trading(date.fromisoformat(last)) or last > target:
        raise ValueError("Check seed or archive")
    day = following(last) if last < target else last
    if day == last and not prev.get("sealed"):
        return None
    keep = prev.get("session") == day
    return dict(
        (
            prev
            if keep
            else dict.fromkeys(
                (
                    "acquisition",
                    "validation",
                    "database",
                    "analytics",
                    "history",
                    "build",
                ),
                "pending",
            )
        ),
        expected=target,
        session=day,
        model="NF-Q2",
        published=prev.get("published", ""),
        sealed=prev.get("sealed", ""),
        lastSuccess=prev.get("lastSuccess"),
        version=prev.get("version"),
        latestAvailable=prev.get("latestAvailable"),
        retries=prev.get("retries", 0) + 1 if keep else 0,
        checked=at.isoformat(),
        failure=None,
        stage="acquisition",
        publication="pending",
    )


def checkpoint(state, stage, **fields):
    state.update(stage=stage, updated=now().isoformat(), **fields)
    write(STATUS, state)


def fail(state, reason):
    stage = state["stage"]
    checkpoint(state, stage, failure=reason, **{stage: "failed"})


class Waiting(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(base, name, token=None):
    u = urlsplit(base)
    if (
        u.scheme != "https"
        or not u.hostname
        or u.username
        or u.password
        or u.query
        or u.fragment
    ):
        raise ValueError("Invalid approved endpoint")
    req = Request(
        base.rstrip("/") + "/" + name,
        headers={"Authorization": "Bearer " + token} if token else {},
    )
    try:
        with build_opener(NoRedirect).open(req, timeout=35) as r:
            if r.status == 204:
                raise Waiting(name)
            raw = r.read(32 * 1024**2 + 1)
            if r.status != 200 or len(raw) > 32 * 1024**2 or not raw:
                raise ValueError("Invalid response for " + name)
            return raw
    except HTTPError as ex:
        if ex.code in (404, 425):
            raise Waiting(name) from None
        raise ValueError(f"HTTP {ex.code} for {name}") from None
    except (URLError, TimeoutError):
        raise ValueError("Network error for " + name) from None


def receive(day, state, get=fetch):
    if os.getenv("NF_FEED_AUTHORIZED") != "yes":
        raise ValueError("Source authorization required")
    folder = INBOX / day
    key = date.fromisoformat(day).strftime("%d%m%Y")
    base = os.environ["NF_FEED_BASE"]
    market = os.getenv("NF_BHAV_BASE") or base
    token = os.getenv("NF_FEED_TOKEN")
    raw = get(
        market, "sec_bhavdata_full_" + key + ".csv", token if base == market else None
    )
    checkpoint(state, "validation", latestAvailable=day, acquisition="received")
    info = json.loads(get(base, day + "/evidence.json", token))
    if info["day"] != day or not info["source"] or info["complete"] is not True:
        raise ValueError("Incomplete provider evidence")
    if datetime.fromisoformat(info["observedAt"]) != close_time(
        date.fromisoformat(day)
    ):
        raise ValueError("Unverified closing timestamp")
    for old, new in info.get("corrections", {}).items():
        if (
            date.fromisoformat(old) >= date.fromisoformat(day)
            or str(date.fromisoformat(old)) != old
        ):
            raise ValueError("Invalid correction date")
        orig = read(ROOT / "journal" / "receipts" / (old + ".json"))
        if (
            orig.get("bhav") != new
            and read(ROOT / "resolution" / (old + ".json")).get("accepted") != new
        ):
            alert = (
                ROOT / "journal/corrections" / old / (sha(str(new).encode()) + ".json")
            )
            if not alert.exists():
                write(alert, dict(original=orig.get("bhav"), revision=new, seen=day))
            raise ValueError("Review correction " + old)
    if sha(raw) != info["hashes"]["bhav"]:
        raise ValueError("Bhavcopy digest mismatch")
    write(folder / "bhav.csv", raw)
    for key in ("indices", "caps"):
        blob = get(base, day + "/" + key + ".csv", token)
        if sha(blob) != info["hashes"][key]:
            raise ValueError("Unverified " + key)
        write(folder / (key + ".csv"), blob)
    # The provider can attest existing exchange listing files instead of
    # supplying an additional proprietary identifier table. Preserve exact bytes.
    listings = ("EQUITY_L.csv", "SME_EQUITY_L.csv")
    if any(name in info["hashes"] for name in listings):
        for name in listings:
            blob = get(base, day + "/" + name, token)
            if sha(blob) != info["hashes"].get(name):
                raise ValueError("Listing digest mismatch " + name)
            write(folder / name, blob)
    write(folder / "evidence.json", info)


def status_error(s, e):
    # Operational details stay private, never serialize HTTP headers or bodies.
    msg = str(e)[:180] if isinstance(e, (ValueError, KeyError)) else type(e).__name__
    fail(s, msg)
    print("Failed stage", s["stage"], file=sys.stderr)


PUBLIC = "https://raw.githubusercontent.com/atharvajamkhandi-max/NorthFlow"


def revision(value):
    if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{40}", value):
        raise ValueError("Invalid upstream revision")
    return value


def published_source(s, get=fetch):
    if os.getenv("NF_REUSE_AUTHORIZED") != "yes":
        raise ValueError("Snapshot reuse authorization required")
    day = s["session"]
    if s.get("snapshot") and s.get("sourceCommit"):
        revision(s["snapshot"])
        revision(s["sourceCommit"])
        return
    index = json.loads(get(PUBLIC, "nf2-data/sessions.json"))
    if day not in index:
        raise Waiting("upstream export " + day)
    snap = revision(index[day])
    base = PUBLIC + "/" + snap
    if json.loads(get(base, "status.json"))["day"] != day:
        raise ValueError("Snapshot date mismatch")
    source = revision(get(base, "source").decode().strip())
    checkpoint(s,"validation",snapshot=snap,sourceCommit=source,
               preparedAt=now().isoformat(),latestAvailable=day,acquisition="pinned")


def probe(at, seed):
    previous = read(STATUS)
    mode = os.getenv("NF_INPUT_MODE", "enhanced")
    if mode not in ("analysis", "enhanced") or previous.get("mode", "enhanced") != mode and previous:
        raise ValueError("Separate checkpoints required for each mode")
    s = plan(previous, at, seed)
    if not s:
        if previous.get("published"):
            receipt = read(ROOT/"published"/(previous["published"]+".json"))
            if not previous.get("version") or previous["version"] != receipt.get("version") or receipt.get("day") != previous["published"]:
                raise ValueError("Missing or mismatched private publication receipt")
        return False
    checkpoint(s, "acquisition", mode=mode)
    try:
        if mode == "analysis":
            published_source(s)
        elif s["session"] != s["sealed"]:
            receive(s["session"], s)
        return True
    except Waiting as e:
        checkpoint(
            s, s["stage"], failure="Pending " + str(e), **{s["stage"]: "waiting"}
        )
        return False
    except Exception as e:
        status_error(s, e)
        raise


def persist(paths):
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return

    def git(*cmd):
        return subprocess.run(
            ["git", "-C", str(ROOT), *cmd], check=True, capture_output=True
        ).stdout

    if git("branch", "--show-current").strip() != b"private-state":
        raise ValueError("Wrong storage branch")
    git("add", "--sparse", "-f", "--", *paths)
    if git("diff", "--cached", "--name-only"):
        git(
            "-c",
            "user.name=NorthFlow Close",
            "-c",
            "user.email=actions@users.noreply.github.com",
            "commit",
            "-m",
            "Private daily checkpoint",
        )
    git("push", "origin", "HEAD:refs/heads/private-state")


if __name__ == "__main__":
    task = sys.argv[1]
    if task == "probe":
        needed = probe(now(), os.environ["NF_SEED"])
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            if needed and read(STATUS).get("mode") == "analysis":
                for key in ("sourceCommit", "snapshot"):
                    print(key + "=" + revision(read(STATUS)[key]), file=out)
            print("work=" + ("yes" if needed else "no"), file=out)
    elif task == "flush" and STATUS.exists():
        s = read(STATUS)
        if (
            os.getenv("RUN_STATUS") in ("failure", "cancelled")
            and not s.get("failure")
            and s["stage"] != "complete"
        ):
            fail(s, "Runner stopped during " + s["stage"])
        if os.getenv("RUN_STATUS") != "success" or s["stage"] != "complete":
            persist(["journal"])
