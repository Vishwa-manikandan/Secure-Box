"""Pages must not get slower with every project, scan or finding."""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.db.models import Finding, Project, Remediation, Scan, utcnow

SEVERITIES = ("low", "critical", "medium", "high")


def _fill(client: TestClient, projects: int) -> list[str]:
    owner = client.user_id  # type: ignore[attr-defined]
    ids = []
    with client.app.state.db.session() as session:  # type: ignore[attr-defined]
        for number in range(projects):
            project = Project(
                owner_id=owner,
                name=f"service-{number}",
                source_type="upload",
                repository_path=f"/none/{number}",
            )
            session.add(project)
            session.flush()
            for age in range(3):
                scan = Scan(
                    id=f"{number}-{age}",
                    owner_id=owner,
                    project_id=project.id,
                    target="t",
                    target_name=project.name,
                    status="completed",
                    created_at=utcnow() - timedelta(days=age * 5, minutes=number),
                    findings_count=8 - age,
                    severity_counts={"critical": 2},
                )
                session.add(scan)
                session.flush()
                for index in range(8):
                    session.add(
                        Finding(
                            scan_id=scan.id,
                            rule_id=f"RULE-{index}",
                            title="100% unsafe" if index == 0 else "eval",
                            severity=SEVERITIES[index % 4],
                            category="insecure_code",
                            path=f"src/file_{index}.py",
                            line=index + 1,
                            column=1,
                            snippet="x",
                            fingerprint=f"{number}-{age}-{index}",
                        )
                    )
                ids.append(scan.id)
            session.add(
                Remediation(
                    id=f"fix-{number}",
                    scan_id=f"{number}-0",
                    fingerprint=f"{number}-0-1",
                    rule_id="RULE-1",
                    path="src/file_1.py",
                    patch="--- a",
                )
            )
    return ids


def _queries(client: TestClient, path: str) -> int:
    count = 0

    def add(*_: object) -> None:
        nonlocal count
        count += 1

    engine = client.app.state.db.engine  # type: ignore[attr-defined]
    event.listen(engine, "before_cursor_execute", add)
    try:
        assert client.get(path).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", add)
    return count


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/overview",
        "/api/v1/overview/projects?limit=100",
        "/api/v1/scans?limit=100",
        "/api/v1/remediations?limit=100",
    ],
)
def test_query_count_does_not_grow_with_projects(client: TestClient, path: str) -> None:
    _fill(client, 40)
    assert _queries(client, path) <= 14


def test_overview_uses_the_newest_scan_of_every_project(client: TestClient) -> None:
    _fill(client, 12)
    body = client.get("/api/v1/overview").json()
    assert body["projects_total"] == 12
    page = client.get("/api/v1/overview/projects").json()
    assert body["projects"] == page["items"][:5]
    assert {project["last_scan_id"] for project in page["items"]} == {
        f"{number}-0" for number in range(12)
    }
    assert sorted(project["number"] for project in page["items"]) == [*range(1, 13)]
    assert body["open_total"] == 24
    assert body["score_change"] == 0
    assert sum(slot["scans"] for slot in body["activity_slots"]) == 24
    assert len(body["activity"]) == 5


def test_findings_come_in_pages_most_severe_first(client: TestClient) -> None:
    scan = _fill(client, 1)[0]
    url = f"/api/v1/scans/{scan}/findings"
    first = client.get(url, params={"limit": 3}).json()
    rest = client.get(url, params={"limit": 50, "offset": 3}).json()
    assert first["total"] == rest["total"] == 8
    order = [item["severity"] for item in first["items"] + rest["items"]]
    assert order == [name for name in ("critical", "high", "medium", "low") for _ in range(2)]


@pytest.mark.parametrize(
    ("params", "total"),
    [
        ({"severity": "urgent"}, 4),
        ({"severity": "low"}, 2),
        ({"severity": "info"}, 0),
        ({"q": "FILE_3 eval"}, 1),
        ({"q": "100%"}, 1),
        ({"q": "%"}, 1),
        ({"q": "nothing"}, 0),
        ({"fingerprint": "0-0-5"}, 1),
    ],
)
def test_findings_can_be_filtered(client: TestClient, params: dict[str, str], total: int) -> None:
    scan = _fill(client, 1)[0]
    assert client.get(f"/api/v1/scans/{scan}/findings", params=params).json()["total"] == total


def test_scan_summary_leaves_findings_out(client: TestClient) -> None:
    scan = _fill(client, 1)[0]
    body = client.get(f"/api/v1/scans/{scan}/summary").json()
    assert body["id"] == scan
    assert "coverage" in body
    assert "findings" not in body


def test_findings_of_other_accounts_are_not_found(client: TestClient) -> None:
    scan = _fill(client, 1)[0]
    with client.app.state.db.session() as session:  # type: ignore[attr-defined]
        session.get(Scan, scan).owner_id = None
    for path in ("findings", "summary"):
        assert client.get(f"/api/v1/scans/{scan}/{path}").status_code == 404


def test_projects_can_be_searched(client: TestClient) -> None:
    _fill(client, 12)
    body = client.get("/api/v1/projects", params={"q": "service 11"}).json()
    assert [item["name"] for item in body["items"]] == ["service-11"]
