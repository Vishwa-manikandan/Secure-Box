from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.models import Finding, Scan
from app.main import create_app
from app.services.reports import validate_sarif_structure
from tests.conftest import SignedInClient, adopt_scans

RAW_AWS_KEY = "AKIAIOSFODNN7EXAMPLE"
RAW_PASSWORD = "Zx9!kLm2#Qp7Rt4v"


def create_scan(client: TestClient, target: Path, label: str | None = None) -> dict[str, object]:
    response = client.post(
        "/api/v1/scans",
        params={"wait": "true"},
        json={"target": str(target), "label": label},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _persist_scan(settings: Settings, **overrides: object) -> str:
    """Persist a scan directly to exercise report rendering for states not
    easily produced by the normal scan path (e.g. failed/partial)."""
    from app.db.session import Database

    database = Database(settings.database_url)
    database.create_all()
    scan_id = str(overrides.pop("id", "persisted-test-scan"))
    with database.session() as session:
        scan = Scan(
            id=scan_id,
            label=overrides.pop("label", "persisted"),
            target=str(overrides.pop("target", "persisted-target")),
            target_name=str(overrides.pop("target_name", "persisted-target")),
            status=str(overrides.pop("status", "completed")),
            created_at=overrides.pop("created_at", datetime.now(UTC)),
            completed_at=overrides.pop("completed_at", datetime.now(UTC)),
            duration_ms=int(overrides.pop("duration_ms", 12)),
            files_discovered=int(overrides.pop("files_discovered", 0)),
            files_scanned=int(overrides.pop("files_scanned", 0)),
            files_skipped=int(overrides.pop("files_skipped", 0)),
            findings_count=int(overrides.pop("findings_count", 0)),
            severity_counts=dict(overrides.pop("severity_counts", {}) or {}),
            coverage=dict(overrides.pop("coverage", {}) or {}),
            error=overrides.pop("error", None),
        )
        findings_data = list(overrides.pop("findings", []) or [])
        scan.findings = [
            Finding(scan_id=scan.id, **data)
            for data in findings_data  # type: ignore[arg-type]
        ]
        scan.findings_count = len(scan.findings)
        session.add(scan)
        session.commit()
    database.dispose()
    return scan_id


def test_json_report_matches_persisted_scan(client: TestClient, sample_repo: Path) -> None:
    created = create_scan(client, sample_repo, "report-json")
    response = client.get(f"/api/v1/scans/{created['id']}/report", params={"format": "json"})

    assert response.status_code == 200
    assert "application/json" in response.headers["content-type"]
    assert "attachment" in response.headers["content-disposition"]
    assert response.headers["content-disposition"].endswith(f'{created["id"]}.json"')

    body = response.json()
    assert body["format"] == "json"
    assert body["scan"]["scan_id"] == created["id"]
    assert body["scan"]["status"] == "completed"
    assert body["scan"]["created_at"]
    assert body["scan"]["completed_at"] is not None
    assert body["scan"]["files_scanned"] == created["files_scanned"]
    assert body["summary"]["total_findings"] == created["findings_count"]
    assert body["summary"]["severity_breakdown"] == created["severity_counts"]
    assert len(body["findings"]) == created["findings_count"]
    returned = {(f["rule_id"], f["file"], f["line"], f["column"]) for f in body["findings"]}
    expected = {(f["rule_id"], f["path"], f["line"], f["column"]) for f in created["findings"]}
    assert returned == expected
    assert body["scan"]["scanner_engines"]


def test_markdown_report_contains_required_sections(client: TestClient, sample_repo: Path) -> None:
    created = create_scan(client, sample_repo)
    response = client.get(f"/api/v1/scans/{created['id']}/report?format=markdown")

    assert response.status_code == 200
    assert "text/markdown" in response.headers["content-type"]
    assert response.headers["content-disposition"].endswith(f'{created["id"]}.md"')
    text = response.text
    assert "# Securebox Scan Report" in text
    assert "## Executive Summary" in text
    assert "## Scan Metadata" in text
    assert "## Severity Breakdown" in text
    assert "## Coverage and Limitations" in text
    assert "## Findings" in text
    assert created["id"] in text
    assert "Recommended Remediation" in text or "No findings were recorded" in text


def test_sarif_report_is_valid_and_matches_scan(client: TestClient, sample_repo: Path) -> None:
    created = create_scan(client, sample_repo)
    response = client.get(f"/api/v1/scans/{created['id']}/report", params={"format": "sarif"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/sarif+json")
    assert response.headers["content-disposition"].endswith(f'{created["id"]}.sarif"')

    document = response.json()
    assert validate_sarif_structure(document) == []
    assert document["version"] == "2.1.0"
    run = document["runs"][0]
    assert run["tool"]["driver"]["name"] == "Securebox"
    assert run["invocations"][0]["executionSuccessful"] is True
    results = run["results"]
    assert len(results) == created["findings_count"]
    assert {r["ruleId"] for r in results} == {f["rule_id"] for f in created["findings"]}
    for result in results:
        assert result["level"] in {"error", "warning", "note"}
        region = result["locations"][0]["physicalLocation"]["region"]
        assert region["startLine"] >= 1
        uri = result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
        assert "\\" not in uri


def test_existing_sarif_route_still_returns_generated_content(
    client: TestClient, sample_repo: Path
) -> None:
    created = create_scan(client, sample_repo)
    response = client.get(f"/api/v1/scans/{created['id']}/sarif")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/sarif+json")
    assert "attachment" in response.headers["content-disposition"]
    document = response.json()
    assert validate_sarif_structure(document) == []
    assert len(document["runs"][0]["results"]) == created["findings_count"]


def test_reports_mask_secrets_across_all_formats(client: TestClient, sample_repo: Path) -> None:
    created = create_scan(client, sample_repo)
    for fmt in ("json", "markdown", "sarif"):
        response = client.get(f"/api/v1/scans/{created['id']}/report", params={"format": fmt})
        assert response.status_code == 200, fmt
        text = response.text
        assert RAW_AWS_KEY not in text, fmt
        assert RAW_PASSWORD not in text, fmt


def test_masking_is_idempotent_for_persisted_evidence(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings()
    scan_id = _persist_scan(
        settings,
        id="idempotent-scan",
        status="completed",
        findings=[
            {
                "rule_id": "SECRET-AWS-ACCESS-KEY",
                "title": "AWS access key ID",
                "severity": "critical",
                "category": "secret",
                "path": "app.py",
                "line": 1,
                "column": 1,
                "snippet": "AWS_ACCESS_KEY_ID = '[REDACTED]'",
                "fingerprint": "abc123",
                "cwe": "CWE-798",
                "remediation": "Rotate and remove.",
            }
        ],
    )
    with SignedInClient(create_app(settings)) as client:
        adopt_scans(settings, client.user_id)
        first = client.get(f"/api/v1/scans/{scan_id}/report?format=json").json()
        second = client.get(f"/api/v1/scans/{scan_id}/report?format=json").json()
    assert first == second
    snippet = first["findings"][0]["evidence"]["snippet"]
    assert snippet == "AWS_ACCESS_KEY_ID = '[REDACTED]'"
    assert RAW_AWS_KEY not in json.dumps(first)


def test_reports_do_not_trust_unmasked_database_evidence(
    make_settings: Callable[..., Settings],
) -> None:
    settings = make_settings()
    scan_id = _persist_scan(
        settings,
        id="unmasked-evidence-scan",
        status="completed",
        findings=[
            {
                "rule_id": "SECRET-AWS-ACCESS-KEY",
                "title": "AWS access key ID",
                "severity": "critical",
                "category": "secret",
                "path": "app.py",
                "line": 1,
                "column": 1,
                "snippet": f"AWS_ACCESS_KEY_ID = '{RAW_AWS_KEY}'",
                "fingerprint": "def456",
                "cwe": "CWE-798",
                "remediation": "Rotate and remove.",
            }
        ],
    )
    with SignedInClient(create_app(settings)) as client:
        adopt_scans(settings, client.user_id)
        for fmt in ("json", "markdown", "sarif"):
            response = client.get(f"/api/v1/scans/{scan_id}/report", params={"format": fmt})
            assert response.status_code == 200, fmt
            assert RAW_AWS_KEY not in response.text, fmt


def test_empty_findings_reports(client: TestClient, tmp_path: Path) -> None:
    clean_repo = tmp_path / "clean"
    clean_repo.mkdir()
    (clean_repo / "README.md").write_text("safe\n", encoding="utf-8")
    created = create_scan(client, clean_repo)

    json_body = client.get(f"/api/v1/scans/{created['id']}/report?format=json").json()
    assert json_body["summary"]["total_findings"] == 0
    assert json_body["findings"] == []

    md = client.get(f"/api/v1/scans/{created['id']}/report?format=markdown").text
    assert "No findings were recorded" in md

    sarif = client.get(f"/api/v1/scans/{created['id']}/sarif").json()
    assert validate_sarif_structure(sarif) == []
    assert sarif["runs"][0]["results"] == []


def test_failed_scan_report_is_accurate(make_settings: Callable[..., Settings]) -> None:
    settings = make_settings()
    scan_id = _persist_scan(
        settings,
        id="failed-scan",
        status="failed",
        completed_at=datetime.now(UTC),
        error="Scan failed during analysis.",
        coverage={"files_discovered": 3, "files_scanned": 1, "files_skipped": 0, "notes": []},
        findings_count=0,
        findings=[],
    )
    with SignedInClient(create_app(settings)) as client:
        adopt_scans(settings, client.user_id)
        json_body = client.get(f"/api/v1/scans/{scan_id}/report?format=json").json()
        assert json_body["scan"]["status"] == "failed"
        assert json_body["summary"]["is_complete"] is False
        assert json_body["scan"]["error"]

        md = client.get(f"/api/v1/scans/{scan_id}/report?format=markdown").text
        assert "failed" in md.lower()
        assert "incomplete" in md.lower() or "not complete" in md.lower()

        sarif = client.get(f"/api/v1/scans/{scan_id}/report?format=sarif").json()
        assert validate_sarif_structure(sarif) == []
        assert sarif["runs"][0]["invocations"][0]["executionSuccessful"] is False


def test_incomplete_scan_status_is_represented(make_settings: Callable[..., Settings]) -> None:
    settings = make_settings()
    scan_id = _persist_scan(
        settings,
        id="incomplete-scan",
        status="partial",
        completed_at=datetime.now(UTC),
        coverage={
            "files_discovered": 10,
            "files_scanned": 4,
            "files_skipped": 6,
            "truncated": True,
            "notes": ["File limit reached."],
        },
        findings=[],
    )
    with SignedInClient(create_app(settings)) as client:
        adopt_scans(settings, client.user_id)
        json_body = client.get(f"/api/v1/scans/{scan_id}/report?format=json").json()
        assert json_body["scan"]["status"] == "partial"
        assert json_body["summary"]["is_complete"] is False

        sarif = client.get(f"/api/v1/scans/{scan_id}/sarif").json()
        assert sarif["runs"][0]["invocations"][0]["executionSuccessful"] is False
        assert sarif["runs"][0]["invocations"][0]["properties"]["scanStatus"] == "partial"


def test_unknown_scan_id_rejected_for_all_formats(client: TestClient) -> None:
    for fmt in ("json", "markdown", "sarif"):
        response = client.get("/api/v1/scans/does-not-exist/report", params={"format": fmt})
        assert response.status_code == 404, fmt
        assert response.json()["error"]["code"] == "scan_not_found"
    assert client.get("/api/v1/scans/does-not-exist/sarif").status_code == 404


def test_unsupported_format_rejected(client: TestClient, sample_repo: Path) -> None:
    created = create_scan(client, sample_repo)
    response = client.get(f"/api/v1/scans/{created['id']}/report", params={"format": "xml"})
    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "unsupported_report_format"
    assert "json" in json.dumps(body["error"].get("details", {})).lower()


def test_report_filenames_and_content_types(client: TestClient, sample_repo: Path) -> None:
    created = create_scan(client, sample_repo)
    cases = [
        ("json", "application/json", ".json"),
        ("markdown", "text/markdown", ".md"),
        ("md", "text/markdown", ".md"),
        ("sarif", "application/sarif+json", ".sarif"),
    ]
    for fmt, ctype, ext in cases:
        response = client.get(f"/api/v1/scans/{created['id']}/report", params={"format": fmt})
        assert response.status_code == 200, fmt
        assert ctype in response.headers["content-type"], fmt
        disposition = response.headers["content-disposition"]
        assert disposition.startswith("attachment;"), fmt
        assert ext in disposition, fmt
        assert created["id"] in disposition, fmt
        filename = disposition.split("filename=", 1)[1].strip('"')
        assert "/" not in filename and "\\" not in filename, fmt


def test_report_generation_uses_only_persisted_records(client: TestClient) -> None:
    # No fabricated ID can produce a report.
    response = client.get("/api/v1/scans/not-persisted/report?format=json")
    assert response.status_code == 404
