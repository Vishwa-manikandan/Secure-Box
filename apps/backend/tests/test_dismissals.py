"""Findings that a person marks as no problem."""

from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.models import Finding
from app.main import create_app
from app.services.dismissals import finding_identity
from tests.conftest import SignedInClient, sign_up
from tests.test_scan_lifecycle import wait_for_terminal


def _zip(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    return buffer.getvalue()


def _upload(client: TestClient, files: dict[str, str], project: int | None = None):  # type: ignore[no-untyped-def]
    response = client.post(
        "/api/v1/projects/upload",
        params={"name": "Shop"} if project is None else {"project_id": project},
        content=_zip(files),
        headers={"Content-Type": "application/zip"},
    )
    assert response.status_code == 201, response.text
    return wait_for_terminal(client, response.json()["scan"]["id"])


CODE = "def a(x):\n    return eval(x)\n\n\ndef b(c):\n    return subprocess.run(c, shell=True)\n"


def _change(client: TestClient, scan: dict, fingerprint: str, method: str = "POST"):  # type: ignore[no-untyped-def,type-arg]
    return client.request(
        method,
        f"/api/v1/scans/{scan['id']}/findings/{fingerprint}/dismiss",
        **({"json": {"reason": "false_positive"}} if method == "POST" else {}),
    )


def test_an_ignored_finding_leaves_every_count_and_stays_ignored(settings: Settings) -> None:
    with SignedInClient(create_app(settings)) as client:
        first = _upload(client, {"app.py": CODE})
        assert first["findings_count"] == 2
        finding = next(item for item in first["findings"] if "shell" in item["snippet"])
        proposed = client.post(
            "/api/v1/remediations",
            json={"scan_id": first["id"], "fingerprint": finding["fingerprint"]},
        )
        assert proposed.status_code == 201

        changed = _change(client, first, finding["fingerprint"])
        assert changed.status_code == 200, changed.text
        assert changed.json()["findings_count"] == 1
        assert changed.json()["dismissed_count"] == 1
        assert _change(client, first, finding["fingerprint"]).status_code == 200

        overview = client.get("/api/v1/overview").json()
        assert overview["open_total"] == 1
        assert all(item["fingerprint"] != finding["fingerprint"] for item in overview["priorities"])
        assert client.get("/api/v1/remediations").json()["total"] == 0
        report = client.get(f"/api/v1/scans/{first['id']}/report?format=json").json()
        assert len(report["findings"]) == 1
        assert report["scan"]["ignored_count"] == 1
        listed = client.get(f"/api/v1/scans/{first['id']}/findings?severity=ignored").json()
        assert [item["fingerprint"] for item in listed["items"]] == [finding["fingerprint"]]

        # The code moved down, so the fingerprint is another one.
        second = _upload(client, {"app.py": "import os\n\n" + CODE}, first["project_id"])
        assert second["findings_count"] == 1
        assert second["dismissed_count"] == 1
        compared = client.get(f"/api/v1/scans/{second['id']}/compare").json()
        assert compared["counts"]["new"] == compared["counts"]["fixed"] == 0

        listed = client.get(f"/api/v1/scans/{second['id']}/findings?severity=ignored").json()
        restored = _change(client, second, listed["items"][0]["fingerprint"], "DELETE")
        assert restored.json()["findings_count"] == 2
        assert client.get(f"/api/v1/scans/{first['id']}").json()["findings_count"] == 2


def test_only_the_owner_can_ignore_a_finding(settings: Settings) -> None:
    app = create_app(settings)
    with SignedInClient(app) as owner:
        scan = _upload(owner, {"app.py": CODE})
        other = TestClient(app)
        sign_up(other, "other@example.com")
        fingerprint = scan["findings"][0]["fingerprint"]
        assert _change(other, scan, fingerprint).status_code == 404
        assert _change(other, scan, fingerprint, "DELETE").status_code == 404
        assert _change(owner, scan, "0" * 16).status_code == 404


def _finding(**values: object) -> Finding:
    base = {"rule_id": "R", "path": "a.py", "snippet": "x", "fingerprint": "1", "category": "c"}
    return Finding(**{**base, **values})


def test_a_new_secret_or_a_new_advisory_is_a_new_problem() -> None:
    assert finding_identity(_finding()) == finding_identity(_finding(fingerprint="2"))
    masked = {"category": "secret", "snippet": "key = AK****"}
    assert finding_identity(_finding(**masked)) != finding_identity(
        _finding(**{**masked, "fingerprint": "2"})
    )
    old = {"details": {"advisories": [{"id": "GHSA-1"}]}}
    new = {"details": {"advisories": [{"id": "GHSA-1"}, {"id": "GHSA-2"}]}}
    assert finding_identity(_finding(**old)) != finding_identity(_finding(**new))
