from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient


def test_scan_outside_roots_is_rejected(client: TestClient, tmp_path: Path) -> None:
    response = client.post("/api/v1/scans", json={"target": str(tmp_path.parent)})
    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "invalid_scan_target"
    assert error["requestId"]


def test_traversal_attempt_is_rejected(client: TestClient, tmp_path: Path) -> None:
    response = client.post("/api/v1/scans", json={"target": "../"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_scan_target"


def test_missing_target_is_rejected(client: TestClient, tmp_path: Path) -> None:
    response = client.post("/api/v1/scans", json={"target": str(tmp_path / "missing")})
    assert response.status_code == 400
    assert response.json()["error"]["message"] == "Target does not exist."


def test_rejected_scan_is_not_persisted(client: TestClient, tmp_path: Path) -> None:
    client.post("/api/v1/scans", json={"target": str(tmp_path.parent)})
    history = client.get("/api/v1/scans").json()
    assert history["total"] == 0


def test_empty_target_fails_validation(client: TestClient) -> None:
    response = client.post("/api/v1/scans", json={"target": ""})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_oversized_label_fails_validation(client: TestClient, tmp_path: Path) -> None:
    response = client.post("/api/v1/scans", json={"target": str(tmp_path), "label": "x" * 200})
    assert response.status_code == 422
