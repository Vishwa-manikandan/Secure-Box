from __future__ import annotations

import sqlite3
from collections.abc import Callable
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from tests.conftest import SignedInClient


def create_scan(client: TestClient, target: Path, label: str | None = None) -> dict[str, object]:
    response = client.post(
        "/api/v1/scans",
        params={"wait": "true"},
        json={"target": str(target), "label": label},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_scan_detects_secrets_and_insecure_code(client: TestClient, sample_repo: Path) -> None:
    body = create_scan(client, sample_repo, "sample")

    rules = {finding["rule_id"] for finding in body["findings"]}
    assert "SECRET-AWS-ACCESS-KEY" in rules
    assert "SECRET-GENERIC-CREDENTIAL" in rules
    assert "SEC-PY-001" in rules
    assert "SEC-PY-004" in rules
    assert body["label"] == "sample"
    assert body["status"] == "completed"
    assert body["findings_count"] == len(body["findings"])
    assert body["severity_counts"]["critical"] >= 1


def test_scan_reports_complete_coverage(client: TestClient, sample_repo: Path) -> None:
    body = create_scan(client, sample_repo)
    coverage = body["coverage"]

    assert body["files_scanned"] == 2
    assert body["files_skipped"] == 1
    assert coverage["skipped"][0]["reason"] == "binary"
    assert coverage["skipped_counts"] == {"binary": 1}
    assert coverage["truncated"] is False
    assert body["files_discovered"] == body["files_scanned"] + body["files_skipped"]


def test_response_never_contains_raw_secret(client: TestClient, sample_repo: Path) -> None:
    body = create_scan(client, sample_repo)
    serialized = str(body)
    assert "AKIAIOSFODNN7EXAMPLE" not in serialized
    assert "Zx9!kLm2#Qp7Rt4v" not in serialized
    for finding in body["findings"]:
        assert "AKIA" not in finding["snippet"]


def test_scan_detail_is_retrievable(client: TestClient, sample_repo: Path) -> None:
    created = create_scan(client, sample_repo)
    response = client.get(f"/api/v1/scans/{created['id']}")
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]
    assert response.json()["findings"] == created["findings"]


def test_missing_scan_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/scans/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "scan_not_found"


def test_scan_history_is_paginated(client: TestClient, sample_repo: Path) -> None:
    create_scan(client, sample_repo, "first")
    create_scan(client, sample_repo, "second")

    response = client.get("/api/v1/scans?limit=1&offset=0")
    body = response.json()
    assert response.status_code == 200
    assert body["total"] == 2
    assert len(body["items"]) == 1
    assert body["items"][0]["label"] == "second"
    assert "findings" not in body["items"][0]


def test_single_file_scan(client: TestClient, sample_repo: Path) -> None:
    body = create_scan(client, sample_repo / "app.py")
    assert body["files_scanned"] == 1
    assert body["files_discovered"] == 1
    assert body["target_name"] == "app.py"


def test_file_limit_is_reported(make_settings: Callable[..., Settings], sample_repo: Path) -> None:
    settings = make_settings(max_files=1)
    with SignedInClient(create_app(settings)) as limited:
        body = create_scan(limited, sample_repo)
    assert body["coverage"]["truncated"] is True
    assert any("File limit" in note for note in body["coverage"]["notes"])


def test_scan_never_persists_raw_secret(
    client: TestClient, settings: Settings, sample_repo: Path
) -> None:
    create_scan(client, sample_repo)
    database_path = settings.database_url.split("///", 1)[1]
    with sqlite3.connect(database_path) as connection:
        rows = connection.execute("SELECT snippet FROM findings").fetchall()
    assert rows
    joined = "\n".join(row[0] for row in rows)
    assert "AKIAIOSFODNN7EXAMPLE" not in joined
    assert "Zx9!kLm2#Qp7Rt4v" not in joined
