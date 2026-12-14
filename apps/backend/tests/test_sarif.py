from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient


def test_sarif_document_matches_scan(client: TestClient, sample_repo: Path) -> None:
    created = client.post(
        "/api/v1/scans", params={"wait": "true"}, json={"target": str(sample_repo)}
    ).json()
    response = client.get(f"/api/v1/scans/{created['id']}/sarif")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/sarif+json")
    assert "attachment" in response.headers["content-disposition"]

    document = response.json()
    assert document["version"] == "2.1.0"
    assert document["runs"][0]["tool"]["driver"]["name"] == "Securebox"

    results = document["runs"][0]["results"]
    assert len(results) == created["findings_count"]
    assert {result["ruleId"] for result in results} == {
        finding["rule_id"] for finding in created["findings"]
    }
    for result in results:
        assert result["level"] in {"error", "warning", "note"}
        assert result["locations"][0]["physicalLocation"]["region"]["startLine"] >= 1
        assert "\\" not in result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]


def test_sarif_for_missing_scan_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/scans/missing/sarif")
    assert response.status_code == 404


def test_rule_catalog_is_exposed(client: TestClient) -> None:
    response = client.get("/api/v1/rules")
    body = response.json()
    assert response.status_code == 200
    assert body["total"] == len(body["rules"]) > 10
    ids = [rule["id"] for rule in body["rules"]]
    assert len(ids) == len(set(ids))
    assert {rule["category"] for rule in body["rules"]} == {
        "secret",
        "insecure_code",
        "confidential_data",
        "dependency",
    }
