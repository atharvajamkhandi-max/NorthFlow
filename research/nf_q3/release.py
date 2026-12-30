"""One validated Worker bundle, then a protected read-back before acknowledging it."""

import os, re, subprocess, time, json
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlsplit
from .control import STATUS, read, sha, status_error, expected, now, NoRedirect
from .daily import APP, record, manifest


def check(site):
    url = urlsplit(site)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.path
        or url.query
        or url.fragment
        or url.username
        or url.password
        or url.hostname.endswith(".workers.dev")
    ):
        raise ValueError("A dedicated Access-protected hostname is required")


def get(path):
    origin = os.environ["NF_SITE"].rstrip("/")
    check(origin)
    req = Request(
        origin + path,
        headers={
            "CF-Access-Client-Id": os.environ["NF_ACCESS_ID"],
            "CF-Access-Client-Secret": os.environ["NF_ACCESS_SECRET"],
            "Cache-Control": "no-cache",
        },
    )
    with build_opener(NoRedirect).open(req, timeout=30) as r:
        if r.status != 200:
            raise ValueError("Protected route unavailable")
        return r.read(25 * 1024 * 1024)


def verify(doc):
    status = json.loads(get("/api/close-status"))
    if not re.fullmatch("[a-f0-9-]{36}", status["version"]):
        raise ValueError("Missing version identifier")
    if status["day"] != doc["day"]:
        return None
    for name in ["market.json", "q2.json", "freshness.json"]:
        if sha(get("/data/" + name)) != sha((APP / "dist/data" / name).read_bytes()):
            return None
    return status["version"]


def wrangler(*args):
    subprocess.run(
        ["node_modules/.bin/wrangler", *args, "--config", "private.jsonc"],
        cwd=APP,
        check=True,
        timeout=420,
        stdin=subprocess.DEVNULL,
    )


def publish(s, doc, probe=verify, run=wrangler, save=record, pause=time.sleep):
    old = s.get("version") or os.getenv("NF_BASELINE_VERSION")
    existing = probe(doc) if old else None
    if existing:
        save(s, doc, existing)
        return
    run("deploy")
    try:
        for delay in [3, 8, 16, 32]:
            pause(delay)
            try:
                version = probe(doc)
            except (OSError, KeyError, ValueError):
                continue
            if version:
                break
        else:
            raise ValueError("Protected version did not match candidate")
    except Exception:
        if old:
            run("rollback", old, "--message", "NF-Q3 post-deploy verification failed")
        raise
    save(s, doc, version)


def main():
    s = read(STATUS)
    try:
        doc = read(Path("candidate.json"))
        check(os.environ["NF_SITE"].rstrip("/"))
        if not re.fullmatch(
            "[a-f0-9-]{36}", s.get("version") or os.getenv("NF_BASELINE_VERSION", "")
        ):
            raise ValueError(
                "First deployment needs a verified private rollback version"
            )
        if not all(
            os.environ[k]
            for k in (
                "NF_ACCESS_ID",
                "NF_ACCESS_SECRET",
                "CLOUDFLARE_API_TOKEN",
                "CLOUDFLARE_ACCOUNT_ID",
            )
        ):
            raise ValueError("Missing deployment credentials")
        if (
            s["stage"] != "publication"
            or s["sealed"] != doc["day"]
            or doc != manifest(APP / "dist")
            or doc["day"] != expected(now())
        ):
            raise ValueError("Release gate failed")
        publish(s, doc)
    except Exception as e:
        status_error(s, e)
        raise


if __name__ == "__main__":
    main()
