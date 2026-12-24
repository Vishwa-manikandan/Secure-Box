from __future__ import annotations

import io
import stat
import time
import zipfile
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.github_import import GitHubClient
from tests.conftest import SignedInClient, sign_up


def _zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def _upload(client: TestClient, body: bytes, **params: object) -> httpx.Response:
    return client.post(
        "/api/v1/projects/upload",
        params=params,  # type: ignore[arg-type]
        content=body,
        headers={"Content-Type": "application/zip"},
    )


def _finish(client: TestClient, scan_id: str) -> dict:
    for _ in range(200):
        body = client.get(f"/api/v1/scans/{scan_id}").json()
        if body["status"] not in {"queued", "running"}:
            return body
        time.sleep(0.05)
    raise AssertionError("scan did not finish")


def test_upload_scan_fix_and_new_version(client: TestClient) -> None:
    vulnerable = {
        "app/run.py": b"import subprocess\nsubprocess.run(cmd, shell=True)\n",
        "app/key.py": b"KEY = 'AKIAIOSFODNN7EXAMPLE'\n",
    }
    created = _upload(client, _zip(vulnerable), name="Shop API")
    assert created.status_code == 201, created.text
    project, scan = created.json()["project"], created.json()["scan"]
    assert "repository_path" not in project
    done = _finish(client, scan["id"])
    assert done["status"] == "completed"
    assert done["project_id"] == project["id"]
    assert done["target"] == "Shop API"
    assert ".securebox" not in str(done)

    overview = client.get("/api/v1/overview").json()
    assert overview["projects"][0]["findings_count"] == done["findings_count"]
    assert overview["open_total"] == done["findings_count"]
    assert 0 < overview["score"] < 100
    assert overview["score_change"] is None
    assert overview["priorities"][0]["severity"] == "critical"

    finding = next(f for f in done["findings"] if f["rule_id"] == "SEC-PY-004")
    request = {"scan_id": done["id"], "fingerprint": finding["fingerprint"]}
    fix = client.post("/api/v1/remediations", json=request).json()
    assert fix["project_name"] == "Shop API"
    assert client.get("/api/v1/overview").json()["pending_fixes_total"] == 1
    client.post(f"/api/v1/remediations/{fix['id']}/approve")
    applied = client.post(f"/api/v1/remediations/{fix['id']}/apply")
    assert applied.json()["status"] == "verified", applied.text

    second = _upload(client, _zip({"app/run.py": b"print('ok')\n"}), project_id=project["id"])
    assert second.status_code == 201, second.text
    assert second.json()["project"]["id"] == project["id"]
    clean = _finish(client, second.json()["scan"]["id"])
    assert clean["findings_count"] == 0
    assert client.get("/api/v1/overview").json()["score"] == 100
    compared = client.get(f"/api/v1/scans/{clean['id']}/compare").json()
    assert compared["counts"]["fixed"] == done["findings_count"]

    stale = client.post("/api/v1/remediations", json=request)
    assert stale.status_code in {400, 409}
    listed = client.get("/api/v1/scans", params={"project_id": project["id"]}).json()
    assert listed["total"] == 2


def test_delete_removes_files_scans_and_is_private(client: TestClient, settings: Settings) -> None:
    created = _upload(client, _zip({"a.py": b"eval(x)\n"}), name="Temp").json()
    project_id = created["project"]["id"]
    _finish(client, created["scan"]["id"])
    stored = settings.resolved_projects_root / "u1" / "uploads"
    assert len(list(stored.iterdir())) == 1

    bob = TestClient(client.app)
    sign_up(bob, "bob@example.com")
    assert bob.get(f"/api/v1/projects/{project_id}").status_code == 404
    assert bob.delete(f"/api/v1/projects/{project_id}").status_code == 404
    assert bob.post(f"/api/v1/projects/{project_id}/scan").status_code == 404
    assert _upload(bob, _zip({"a": b"b"}), project_id=project_id).status_code == 404

    assert client.post(f"/api/v1/projects/{project_id}/scan").status_code == 202
    time.sleep(0.3)
    assert client.delete(f"/api/v1/projects/{project_id}").status_code == 204
    assert list(stored.iterdir()) == []
    assert client.get("/api/v1/scans").json()["total"] == 0


@pytest.mark.parametrize(
    "body",
    [
        b"not a zip",
        _zip({}),
        _zip({"../escape.py": b"x"}),
        _zip({"/etc/passwd": b"x"}),
        _zip({"C:/x.py": b"x"}),
    ],
    ids=["not-a-zip", "empty", "parent", "absolute", "drive"],
)
def test_bad_archives_are_rejected(client: TestClient, settings: Settings, body: bytes) -> None:
    response = _upload(client, body, name="Bad")
    assert response.status_code == 400, response.text
    assert client.get("/api/v1/projects").json()["total"] == 0
    root = settings.resolved_projects_root
    assert not root.exists() or list(root.glob("securebox-upload-*")) == []


def test_links_are_skipped_and_limits_apply(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    link = zipfile.ZipInfo("link.py")
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(link, "/etc/passwd")
        archive.writestr("ok.py", "x = 1\n")
    settings = make_settings(max_upload_bytes=4096, max_repository_bytes=100_000)
    with SignedInClient(create_app(settings)) as client:
        created = _upload(client, buffer.getvalue(), name="Links").json()
        assert _finish(client, created["scan"]["id"])["files_discovered"] == 1
        assert _upload(client, b"x" * 5000, name="Big").status_code == 400
        bomb = _zip({"bomb.txt": b"0" * 200_000})
        assert len(bomb) < 4096
        response = _upload(client, bomb, name="Bomb")
        assert response.status_code == 400
        assert "too large" in response.json()["error"]["message"]


def test_private_repository_is_hidden_behind_the_server_token(
    make_settings: Callable[..., Settings],
) -> None:
    transport = httpx.MockTransport(
        lambda _: httpx.Response(200, json={"private": True, "default_branch": "main"})
    )
    settings = make_settings(github_token="ghp_operatorTokenValue1234567890")
    app = create_app(settings)
    app.state.github_client = GitHubClient(settings, transport=transport)
    with SignedInClient(app) as client:
        response = client.post("/api/v1/projects/import", json={"repository": "corp/private"})
        assert response.status_code == 404


@pytest.mark.parametrize("ref", ["../../user", "a b", "-x", "a..b"])
def test_unsafe_branch_names_are_rejected(client: TestClient, ref: str) -> None:
    client.app.state.github_client = GitHubClient(  # type: ignore[attr-defined]
        client.app.state.settings,  # type: ignore[attr-defined]
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json={})),
    )
    response = client.post("/api/v1/projects/import", json={"repository": "owner/repo", "ref": ref})
    assert response.status_code == 400
    assert "branch name" in response.json()["error"]["message"]
