from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.services.comparisons import ComparisonService
from app.services.reports import validate_sarif_structure


def _write(root: Path, text: str) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / "config.py").write_text(text, encoding="utf-8")


def _scan(client: TestClient, root: Path) -> dict[str, object]:
    response = client.post(
        "/api/v1/scans",
        params={"wait": "true"},
        json={"target": str(root), "label": "compare"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_fixed_and_new_findings_are_tracked(client: TestClient, tmp_path: Path) -> None:
    root = tmp_path / "repo"
    _write(root, "import subprocess\n\ndef run(cmd):\n    return subprocess.run(cmd, shell=True)\n")
    base = _scan(client, root)

    _write(root, "def run(cmd):\n    return cmd\n")
    head = _scan(client, root)

    response = client.get(f"/api/v1/scans/{head['id']}/compare")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["base"]["scan_id"] == base["id"]
    assert body["head"]["scan_id"] == head["id"]
    assert body["counts"]["new"] == 0
    assert body["counts"]["fixed"] >= 1
    assert any(f["rule_id"] == "SEC-PY-004" for f in body["fixed"])
    assert body["counts"]["net_change"] < 0

    # A new finding appears in the next scan.
    _write(root, "def run(cmd):\n    return cmd\n\neval(user_input)\n")
    later = _scan(client, root)
    delta = client.get(f"/api/v1/scans/{later['id']}/compare").json()
    assert delta["counts"]["new"] >= 1
    assert any(f["rule_id"] == "SEC-PY-001" for f in delta["new"])
    assert delta["counts"]["fixed"] == 0


def test_reopened_finding_is_not_reported_as_new(client: TestClient, tmp_path: Path) -> None:
    root = tmp_path / "repo"
    _write(root, "eval(payload)\n")
    first = _scan(client, root)

    _write(root, "value = 1\n")
    second = _scan(client, root)

    _write(root, "eval(payload)\n")
    third = _scan(client, root)

    body = client.get(f"/api/v1/scans/{third['id']}/compare").json()
    assert body["base"]["scan_id"] == second["id"]
    assert body["counts"]["reopened"] == 1
    assert body["counts"]["new"] == 0
    reopened = body["reopened"][0]
    assert reopened["rule_id"] == "SEC-PY-001"
    assert reopened["previously_seen_in"] == first["id"]


def test_explicit_baseline_and_persisted_comparison(
    client: TestClient, tmp_path: Path, settings: Settings
) -> None:
    root = tmp_path / "repo"
    _write(root, "eval(payload)\n")
    first = _scan(client, root)
    _write(root, "value = 1\n")
    second = _scan(client, root)

    response = client.get(
        f"/api/v1/scans/{second['id']}/compare", params={"base_scan_id": first["id"]}
    )
    assert response.status_code == 200
    assert response.json()["base"]["scan_id"] == first["id"]

    from app.db.models import ScanComparison
    from app.db.session import Database

    database = Database(settings.database_url)
    with database.session() as session:
        row = session.query(ScanComparison).one()
        assert row.base_scan_id == first["id"]
        assert row.head_scan_id == second["id"]
        assert row.counts["fixed"] == 1
    database.dispose()


def test_reports_include_comparison(client: TestClient, tmp_path: Path) -> None:
    root = tmp_path / "repo"
    _write(root, "eval(payload)\n")
    base = _scan(client, root)
    _write(root, "value = 1\n")
    head = _scan(client, root)

    report = client.get(
        f"/api/v1/scans/{head['id']}/report",
        params={"format": "json", "base_scan_id": base["id"]},
    )
    assert report.status_code == 200
    assert report.json()["comparison"]["counts"]["fixed"] == 1

    markdown = client.get(
        f"/api/v1/scans/{head['id']}/report",
        params={"format": "markdown", "base_scan_id": base["id"]},
    ).text
    assert "## Changes Since Baseline" in markdown
    assert "**Fixed:** 1" in markdown

    sarif = client.get(
        f"/api/v1/scans/{head['id']}/report",
        params={"format": "sarif", "base_scan_id": base["id"]},
    ).json()
    assert validate_sarif_structure(sarif) == []
    assert sarif["runs"][0]["properties"]["baselineComparison"]["counts"]["fixed"] == 1


def test_compare_requires_a_baseline_and_matching_target(
    client: TestClient, tmp_path: Path
) -> None:
    root = tmp_path / "repo"
    _write(root, "value = 1\n")
    only = _scan(client, root)

    response = client.get(f"/api/v1/scans/{only['id']}/compare")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "no_baseline_scan"

    other = tmp_path / "other"
    _write(other, "value = 1\n")
    other_scan = _scan(client, other)
    mismatch = client.get(
        f"/api/v1/scans/{other_scan['id']}/compare", params={"base_scan_id": only["id"]}
    )
    assert mismatch.status_code == 409
    assert mismatch.json()["error"]["code"] == "comparison_unavailable"

    missing = client.get("/api/v1/scans/does-not-exist/compare")
    assert missing.status_code == 404


def test_incomplete_scan_cannot_be_compared(client: TestClient, tmp_path: Path) -> None:
    root = tmp_path / "repo"
    _write(root, "value = 1\n")
    base = _scan(client, root)

    from app.core.config import Settings as AppSettings
    from app.db.session import Database

    settings = AppSettings(
        environment="test",
        database_url=str(client.app.state.settings.database_url),
        scan_roots=[tmp_path],
        _env_file=None,
    )
    database = Database(settings.database_url)
    with database.session() as session:
        from app.db.models import Scan

        row = Scan(
            owner_id=1,
            id="failed-compare",
            target=str(root),
            target_name="repo",
            status="failed",
            created_at=datetime.fromisoformat(str(base["created_at"])),
        )
        session.add(row)
        session.commit()
    database.dispose()

    response = client.get(
        "/api/v1/scans/failed-compare/compare", params={"base_scan_id": base["id"]}
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "comparison_unavailable"


def test_two_simultaneous_comparisons_both_succeed(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "repo"
    _write(root, "eval(payload)\n")
    _scan(client, root)
    _write(root, "value = 1\n")
    url = f"/api/v1/scans/{_scan(client, root)['id']}"

    build = ComparisonService._build_payload
    overtaken: list[int] = []

    def slow_build(service: ComparisonService, *scans: object) -> dict[str, object]:
        payload = build(service, *scans)  # type: ignore[arg-type]
        if not overtaken:
            overtaken.append(1)
            overtaken.append(client.get(f"{url}/compare").status_code)
        return payload

    store = ComparisonService._store

    def blind_store(service: ComparisonService, *args: object) -> None:
        # The slower request looked before the faster one had stored its row.
        if len(overtaken) == 2:
            monkeypatch.setattr(service.session, "scalar", lambda *_: None)
        store(service, *args)  # type: ignore[arg-type]

    monkeypatch.setattr(ComparisonService, "_build_payload", slow_build)
    monkeypatch.setattr(ComparisonService, "_store", blind_store)

    assert client.get(f"{url}/compare").status_code == 200
    assert overtaken == [1, 200]
