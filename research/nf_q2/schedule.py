"""Run from repo root on a clean runner. Inputs are approved daily exports."""

from .pipeline import (
    VERSION,
    trading,
    IST,
    process,
    completed,
    following,
    archive,
    exclusive,
    atomic,
    digest,
    encode,
)
import argparse, json, os, re, shutil, sqlite3, time, subprocess, tempfile
from datetime import date, datetime
from pathlib import Path


def retry(fn):
    for i in range(3):
        try:
            return fn()
        except (sqlite3.OperationalError, OSError, subprocess.SubprocessError):
            if i == 2:
                raise
            time.sleep(2**i)


def receive(inbox, day):
    folder = inbox / day
    if folder.exists():
        return folder
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise FileNotFoundError(day)
    inbox.mkdir(exist_ok=True, parents=True)

    # Only accept a successful protected default-branch export. A matching
    # artifact name on an unrelated workflow or pull request is insufficient.
    def records(endpoint, key):
        return json.loads(
            subprocess.check_output(
                ["gh", "api", "repos/{owner}/{repo}/actions/" + endpoint], timeout=45
            )
        )[key]

    runs = records(
        "workflows/approved-close.yml/runs?status=success&per_page=40", "workflow_runs"
    )
    trusted = {
        r["id"]
        for r in runs
        if r["head_branch"] == os.environ["GITHUB_REF_NAME"]
        and r["event"] in ("schedule", "workflow_dispatch", "push", "workflow_run")
        and r["head_repository"]["full_name"] == os.environ["GITHUB_REPOSITORY"]
    }
    artifacts = records("artifacts?name=approved-close-" + day, "artifacts")
    run = next(
        (
            a["workflow_run"]["id"]
            for a in artifacts
            if not a["expired"] and a["workflow_run"]["id"] in trusted
        ),
        None,
    )
    if run is None:
        raise ValueError("Waiting for trusted close")
    with tempfile.TemporaryDirectory(dir=inbox) as t:
        subprocess.run(
            [
                "gh",
                "run",
                "download",
                str(run),
                "--name",
                "approved-close-" + day,
                "--dir",
                t,
            ],
            check=True,
            timeout=180,
        )
        # Accommodate CLI versions that extract into a named subdirectory.
        src = Path(t)
        if (src / ("approved-close-" + day)).is_dir():
            src = src / ("approved-close-" + day)
        if not (src / "data/market.json").is_file():
            raise ValueError("Missing export")
        shutil.move(str(src), str(folder))
    return folder


def due(root, target, start):
    history, _ = archive(root)
    if history and history[-1]["day"] > target:
        raise ValueError("Clock behind archive")
    day = (
        following(history[-1]["day"])
        if history and history[-1]["day"] < target
        else target if history else start
    )
    if str(date.fromisoformat(day)) != day or not trading(date.fromisoformat(day)):
        raise ValueError("Invalid start date")
    if not history and day > target:
        raise ValueError("Start not reached")
    while day <= target:
        yield day
        if day == target:
            break
        day = following(day)


def stage(folder, dest, payload):
    if dest.exists():
        raise FileExistsError("Use a clean staging directory")
    m = json.loads((folder / "data/market.json").read_bytes())
    if m["day"] != json.loads(payload)["day"]:
        raise ValueError("Session changed")
    dest.mkdir(parents=True)
    for path in (folder / "data").iterdir():
        if path.name in {"integrity.json", "opportunities.json", "q2.json"}:
            continue
        if (
            not re.fullmatch(
                r"(?:\d+-\d{4}-\d\d-\d\d\.json|(?:ledger|candles)-\d+\.bin|(?:matured|predictions|signals)\.bin|(?:archive|status|research|matches\d+|market|mood)\.json|market\.pdf|lists\.html|filter_replay\.csv)",
                path.name,
            )
            or path.is_symlink()
            or not path.is_file()
        ):
            raise ValueError("Unexpected asset")
        shutil.copyfile(path, dest / path.name)
    atomic(dest / "q2.json", payload)


def run(state, inbox, dest, now, start, receive_fn=receive):
    target = completed(now)
    root = state / VERSION
    with exclusive(state / "job"):
        if (state / "published.json").exists():
            last = json.loads((state / "published.json").read_bytes())
            if last["day"] == target:
                history, _ = archive(root)
                if not history or history[-1]["viewSHA"] != last["viewSHA"]:
                    raise ValueError("State mismatch")
                return False
        for day in due(root, target, start):
            folder = retry(lambda: receive_fn(inbox, day))
            payload = retry(
                lambda: process(root, folder / "data", folder / "market_flow.db", day)
            )
            print("Verified", day, len(payload))
        stage(folder, dest, payload)
        if (
            digest((dest / "market.json").read_bytes())
            != json.loads((folder / "data/integrity.json").read_bytes())["marketSHA"]
        ):
            raise ValueError("Staging mismatch")
        return True


def manifest(web):
    assets = {
        str(p.relative_to(web).as_posix()): digest(p.read_bytes())
        for p in sorted(web.rglob("*"))
        if p.is_file()
    }
    feed = json.loads((web / "data/q2.json").read_bytes())
    if (
        feed["replay"]
        or feed["model"] != VERSION
        or feed["day"] != json.loads((web / "data/market.json").read_bytes())["day"]
    ):
        raise ValueError("Release mismatch")
    return dict(
        day=feed["day"],
        viewSHA=assets["data/q2.json"],
        release=digest(encode(assets)),
        files=len(assets),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["build", "record"])
    parser.add_argument("--state", type=Path, default=Path("private"))
    args = parser.parse_args()
    now = datetime.now(IST)
    app = Path("northflow2")
    if args.operation == "build":
        ok = run(
            args.state,
            Path("inbox"),
            app / "public/data",
            now,
            os.environ["FIRST_SESSION"],
        )
        if ok:
            for cmd in [
                ["npm", "ci", "--ignore-scripts"],
                ["npm", "run", "build", "--", "--mode", "quant"],
                ["node", "validate.mjs"],
            ]:
                subprocess.run(cmd, cwd=app, check=True)
            doc = manifest(app / "dist")
            if doc["day"] != completed(datetime.now(IST)):
                raise ValueError("Session changed")
            atomic(Path("candidate.json"), encode(doc))
            atomic(
                args.state / "versions" / doc["day"] / (doc["release"] + ".json"),
                encode(doc),
                True,
            )
        if "GITHUB_OUTPUT" in os.environ:
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                print("publish=" + ("yes" if ok else "no"), file=f)
    else:
        doc = json.loads(Path("candidate.json").read_bytes())
        if doc != manifest(app / "dist"):
            raise ValueError("Assets changed")
        doc["published"] = now.isoformat()
        atomic(args.state / "published.json", encode(doc))
