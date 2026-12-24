from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.paths import scan_target_key
from app.db.models import ActiveScan, Scan
from app.db.session import Database
from app.scanners import execute_scan
from app.scanners.types import ScanOptions

TERMINAL = {"completed", "failed", "cancelled"}


def create_scan(
    client: TestClient, target: Path, *, wait: bool = True, label: str | None = None
) -> dict[str, object]:
    response = client.post(
        "/api/v1/scans",
        params={"wait": "true"} if wait else None,
        json={"target": str(target), "label": label},
    )
    expected = 201 if wait else 202
    assert response.status_code == expected, response.text
    return response.json()


def wait_for_terminal(client: TestClient, scan_id: str, timeout: float = 15.0) -> dict[str, object]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        body = client.get(f"/api/v1/scans/{scan_id}").json()
        if body["status"] in TERMINAL:
            return body
        time.sleep(0.05)
    raise AssertionError(f"scan {scan_id} did not reach a terminal state: {body}")


def _seed_scan(settings: Settings, status: str, target: Path) -> str:
    database = Database(settings.database_url)
    database.create_all()
    scan_id = str(uuid4())
    with database.session() as session:
        session.add(
            Scan(
                owner_id=1,
                id=scan_id,
                target=str(target),
                target_name=target.name,
                status=status,
                created_at=datetime.now(UTC),
                queued_at=datetime.now(UTC),
            )
        )
        session.flush()
        session.add(ActiveScan(target_key=scan_target_key(target), scan_id=scan_id))
        session.commit()
    database.dispose()
    return scan_id


def _detection_repo(tmp_path: Path) -> Path:
    root = tmp_path / "detections"
    root.mkdir()
    (root / "requirements.txt").write_text("PyYAML==5.3.1\nrequests==2.31.0\n", encoding="utf-8")
    (root / "package.json").write_text(
        '{\n  "dependencies": {\n    "lodash": "^4.17.20"\n  }\n}\n',
        encoding="utf-8",
    )
    (root / "config.py").write_text(
        'DATABASE_URL = "postgres://app:sup3rSecret@db.internal:5432/app"\n'
        'CARD = "4111111111111111"\n'
        'SSN = "123-45-6789"\n'
        'IBAN = "DE89370400440532013000"\n',
        encoding="utf-8",
    )
    certs = root / "certs"
    certs.mkdir()
    (certs / "server.pem").write_text("-----BEGIN CERTIFICATE-----\n", encoding="utf-8")
    return root


def test_async_scan_moves_through_lifecycle(client: TestClient, sample_repo: Path) -> None:
    created = create_scan(client, sample_repo, wait=False)
    assert created["status"] in {"queued", "running", "completed"}

    body = wait_for_terminal(client, str(created["id"]))
    assert body["status"] == "completed"
    assert body["queued_at"] is not None
    assert body["started_at"] is not None
    assert body["completed_at"] is not None
    assert body["error"] is None
    assert body["findings"]
    assert body["findings_count"] == len(body["findings"])


def test_duplicate_scan_is_rejected_while_active(
    client: TestClient, settings: Settings, sample_repo: Path
) -> None:
    active_id = _seed_scan(settings, "running", sample_repo)

    response = client.post("/api/v1/scans", json={"target": str(sample_repo)})
    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "duplicate_scan"
    assert error["details"]["scanId"] == active_id


def test_cancel_queued_scan_and_release_lock(
    client: TestClient, settings: Settings, sample_repo: Path
) -> None:
    scan_id = _seed_scan(settings, "queued", sample_repo)

    response = client.post(f"/api/v1/scans/{scan_id}/cancel")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "cancelled"
    assert body["cancelled_at"] is not None
    assert body["completed_at"] is not None

    again = client.post(f"/api/v1/scans/{scan_id}/cancel")
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "scan_not_cancellable"

    database = Database(settings.database_url)
    with database.session() as session:
        assert session.get(ActiveScan, scan_target_key(sample_repo)) is None
    database.dispose()


def test_cancel_running_scan_requests_cooperative_stop(
    client: TestClient, settings: Settings, sample_repo: Path
) -> None:
    scan_id = _seed_scan(settings, "running", sample_repo)

    response = client.post(f"/api/v1/scans/{scan_id}/cancel")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "running"
    assert body["cancel_requested_at"] is not None
    assert body["cancelled_at"] is None

    # A second request is idempotent while the stop is pending.
    assert client.post(f"/api/v1/scans/{scan_id}/cancel").status_code == 200


def test_cancel_completed_scan_is_rejected(
    client: TestClient, settings: Settings, sample_repo: Path
) -> None:
    scan_id = _seed_scan(settings, "completed", sample_repo)
    response = client.post(f"/api/v1/scans/{scan_id}/cancel")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "scan_not_cancellable"


def test_cancel_unknown_scan_returns_404(client: TestClient) -> None:
    response = client.post("/api/v1/scans/missing/cancel")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "scan_not_found"


def test_cancellation_stops_analysis_cooperatively(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("eval(payload)\n", encoding="utf-8")

    outcome = execute_scan(tmp_path, ScanOptions(), should_cancel=lambda: True)

    assert outcome.cancelled is True
    assert outcome.findings == []
    assert outcome.coverage.files_scanned == 0
    assert outcome.coverage.skipped_counts["cancelled"] == 1
    assert any("cancelled" in note.lower() for note in outcome.coverage.notes)


def test_findings_are_never_duplicated(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("eval(payload)\n", encoding="utf-8")

    outcome = execute_scan(tmp_path, ScanOptions())

    fingerprints = [finding.fingerprint for finding in outcome.findings]
    assert len(fingerprints) == len(set(fingerprints)) == 1


def test_detection_engines_report_confidence_and_locations(
    client: TestClient, tmp_path: Path
) -> None:
    repo = _detection_repo(tmp_path)
    body = create_scan(client, repo)

    rules = {finding["rule_id"] for finding in body["findings"]}
    assert "DEP-PYYAML-5-4" in rules
    assert "DEP-LODASH-4-17-21" in rules
    assert "CONF-CREDIT-CARD" in rules
    assert "CONF-US-SSN" in rules
    assert "CONF-IBAN" in rules
    assert "CONF-CONNECTION-STRING" in rules
    assert "CONF-FILE-PRIVATE-KEY" in rules
    # Pinned and fixed versions must stay quiet.
    assert "DEP-REQUESTS-2-31-0" not in rules

    for finding in body["findings"]:
        assert 0 <= finding["confidence"] <= 100
        assert finding["line"] >= 1
        assert finding["column"] >= 1
        assert finding["snippet"]
        assert finding["fingerprint"]

    card = next(f for f in body["findings"] if f["rule_id"] == "CONF-CREDIT-CARD")
    assert card["end_line"] == card["line"]
    assert "4111111111111111" not in card["snippet"]


def test_inventory_and_language_rollup_are_persisted(client: TestClient, tmp_path: Path) -> None:
    repo = tmp_path / "inventory"
    repo.mkdir()
    (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
    (repo / "view.tsx").write_text("export const a = 1;\n", encoding="utf-8")
    (repo / "notes.md").write_text("# notes\n", encoding="utf-8")

    body = create_scan(client, repo)
    coverage = body["coverage"]

    assert {entry["path"] for entry in coverage["inventory"]} == {
        "app.py",
        "notes.md",
        "view.tsx",
    }
    assert len(coverage["inventory"]) == coverage["files_scanned"]
    assert coverage["files_by_language"] == {"markdown": 1, "python": 1, "typescript": 1}
    assert coverage["inventory_truncated"] is False


def test_failed_scan_persists_error_and_releases_lock(
    client: TestClient, settings: Settings, tmp_path: Path, monkeypatch: Callable[..., None]
) -> None:
    import app.services.scan_runner as runner_module

    def boom(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("analyser exploded")

    monkeypatch.setattr(runner_module, "execute_scan", boom)
    repo = tmp_path / "broken"
    repo.mkdir()
    (repo / "app.py").write_text("x = 1\n", encoding="utf-8")

    body = create_scan(client, repo)
    assert body["status"] == "failed"
    assert body["error_code"] == "RuntimeError"
    assert body["error"] and "Scan failed during analysis." in body["error"]
    assert body["completed_at"] is not None

    database = Database(settings.database_url)
    with database.session() as session:
        assert session.get(ActiveScan, scan_target_key(repo)) is None
    database.dispose()

    # The target can be scanned again after a failure.
    assert (
        client.post(
            "/api/v1/scans", params={"wait": "true"}, json={"target": str(repo)}
        ).status_code
        == 201
    )
