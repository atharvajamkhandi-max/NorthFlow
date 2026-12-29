import json, subprocess
import pytest
from pathlib import Path
from . import schedule as s


def test_trusted_artifact(tmp_path, monkeypatch):
    for k, v in dict(
        GITHUB_ACTIONS="true",
        GITHUB_REF_NAME="main",
        GITHUB_REPOSITORY="example/private",
    ).items():
        monkeypatch.setenv(k, v)
    records = {
        "workflow_runs": [
            dict(
                id=912,
                head_branch="main",
                event="schedule",
                head_repository={"full_name": "example/private"},
            ),
            dict(
                id=913,
                head_branch="main",
                event="pull_request",
                head_repository={"full_name": "example/private"},
            ),
        ],
        "artifacts": [dict(expired=False, workflow_run={"id": 913})],
    }
    monkeypatch.setattr(
        subprocess, "check_output", lambda *args, **kw: json.dumps(records)
    )
    with pytest.raises(ValueError):
        s.receive(tmp_path, "2026-12-28")
    records["artifacts"].append(dict(expired=False, workflow_run={"id": 912}))

    def download(cmd, **kw):
        assert "912" in cmd and "913" not in cmd
        s.atomic(Path(cmd[-1]) / "data/market.json", b"{}")

    monkeypatch.setattr(subprocess, "run", download)
    assert s.receive(tmp_path, "2026-12-28").is_dir()


def test_no_preview_release(tmp_path):
    day = "2026-12-28"
    for name in ["q2", "market"]:
        s.atomic(
            tmp_path / "data" / (name + ".json"),
            s.encode(dict(day=day, model=s.VERSION, replay=True)),
        )
    with pytest.raises(ValueError):
        s.manifest(tmp_path)


def test_no_private_files(tmp_path):
    payload = b'{"day":"2026-12-28"}'
    s.atomic(tmp_path / "data/market.json", payload)
    s.atomic(tmp_path / "data/security-map.json", b"{}")
    with pytest.raises(ValueError):
        s.stage(tmp_path, tmp_path / "web", payload)
