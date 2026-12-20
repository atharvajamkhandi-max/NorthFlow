"""Recover a dashboard read from the published database without modifying the checkout."""

from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
from tempfile import NamedTemporaryFile, gettempdir
from urllib.request import Request, urlopen

from config.settings import BASE_DIR


def _git(*args):
    return subprocess.run(["git", *args], cwd=BASE_DIR, capture_output=True,
                          check=True, timeout=30).stdout


def _published_blob():
    try:
        key = _git("rev-parse", "HEAD:data/market_flow.db").decode().strip()
        if re.fullmatch("[0-9a-f]{40}", key):
            return key, None
    except (OSError, subprocess.SubprocessError):
        pass
    url = "https://api.github.com/repos/atharvajamkhandi-max/NorthFlow/contents/data/market_flow.db?ref=main"
    with urlopen(Request(url, headers={"User-Agent": "NorthFlow"}), timeout=15) as response:
        item = json.load(response)
    return item["sha"], item["download_url"]


def published_snapshot():
    key, url = _published_blob()
    if not re.fullmatch("[0-9a-f]{40}", key):
        raise ValueError("Invalid published database identifier.")
    folder = Path(gettempdir()) / "northflow-eod"
    folder.mkdir(mode=0o700, exist_ok=True)
    path = folder / (key + ".db")
    if path.is_file():
        return path
    if url is None:
        data = _git("cat-file", "blob", key)
    else:
        if not url.startswith("https://raw.githubusercontent.com/atharvajamkhandi-max/NorthFlow/"):
            raise ValueError("Unexpected database download source.")
        with urlopen(url, timeout=45) as response:
            data = response.read(100_000_001)
    digest = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if len(data) > 100_000_000 or digest != key:
        raise ValueError("The published database changed during retrieval.")
    with NamedTemporaryFile(dir=folder, delete=False) as temp:
        temp.write(data)
        temp_path = Path(temp.name)
    try:
        with closing(sqlite3.connect(temp_path.as_uri() + "?mode=ro&immutable=1", uri=True)) as conn:
            if not conn.execute("SELECT date FROM daily_prices LIMIT 1").fetchone():
                raise ValueError("The published database has no price sessions.")
        os.replace(temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)
    return path
