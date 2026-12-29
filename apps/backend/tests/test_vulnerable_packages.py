"""The vulnerability lookup, from the OSV answer to a checked fix."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.scanners.dependencies import (
    OsvClient,
    Vulnerability,
    VulnerabilityDatabaseError,
    find_vulnerable_packages,
    version_key,
)
from app.scanners.packages import PackageRef
from app.scanners.types import Severity
from tests.conftest import FakeVulnerabilities, SignedInClient

JINJA = PackageRef("PyPI", "jinja2", "2.11.2", "requirements.txt", 1)


def _record(name: str, severity: str | None, aliases: list[str], events: list[dict[str, str]]):  # type: ignore[no-untyped-def]
    return {
        "id": name,
        "aliases": aliases,
        "summary": f"Summary of {name}",
        "database_specific": {"severity": severity} if severity else {},
        "affected": [
            {
                "package": {"ecosystem": "PyPI", "name": "Jinja2"},
                "ranges": [{"type": "ECOSYSTEM", "events": events}],
            },
            {
                "package": {"ecosystem": "npm", "name": "jinja2"},
                "ranges": [{"type": "SEMVER", "events": [{"fixed": "99.0"}]}],
            },
        ],
    }


RECORDS = {
    # Two release lines: only the later repair helps 2.11.2.
    "GHSA-aaaa": _record(
        "GHSA-aaaa",
        "MODERATE",
        ["CVE-1"],
        [{"introduced": "0"}, {"fixed": "2.10.1"}, {"introduced": "2.11"}, {"fixed": "2.11.3"}],
    ),
    "PYSEC-1": _record("PYSEC-1", None, ["CVE-1"], [{"introduced": "0"}, {"fixed": "2.11.3"}]),
    "GHSA-bbbb": _record("GHSA-bbbb", "HIGH", ["CVE-2"], [{"introduced": "0"}, {"fixed": "3.1.6"}]),
    "GHSA-gone": {**_record("GHSA-gone", "CRITICAL", [], []), "withdrawn": "2024-01-01"},
}


def _osv(requests: list[httpx.Request], *, status: int = 200) -> OsvClient:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if status != 200:
            return httpx.Response(status)
        if request.url.path == "/v1/querybatch":
            queries = json.loads(request.content)["queries"]
            return httpx.Response(
                200,
                json={
                    "results": [
                        {"vulns": [{"id": name, "modified": "1"} for name in RECORDS]}
                        if query["package"]["name"] == "jinja2"
                        else {}
                        for query in queries
                    ]
                },
            )
        return httpx.Response(200, json=RECORDS[request.url.path.rpartition("/")[2]])

    return OsvClient("https://osv.test", transport=httpx.MockTransport(handler))


def test_one_finding_names_every_problem_once_and_the_version_that_repairs_all() -> None:
    requests: list[httpx.Request] = []
    client = _osv(requests)
    safe = PackageRef("PyPI", "safe", "1.0", "requirements.txt", 2)
    [finding] = find_vulnerable_packages([JINJA, safe], client)

    assert finding.title == "jinja2 2.11.2 has 2 known vulnerabilities"
    assert finding.severity is Severity.HIGH
    assert finding.details is not None
    assert finding.details["fixed_version"] == "3.1.6"
    assert [item["name"] for item in finding.details["advisories"]] == ["CVE-2", "CVE-1"]
    assert "3.1.6" in finding.remediation

    # Only names and versions leave the server.
    sent = json.loads(requests[0].content)["queries"][0]
    assert sent == {"package": {"ecosystem": "PyPI", "name": "jinja2"}, "version": "2.11.2"}

    count = len(requests)
    find_vulnerable_packages([JINJA], client)
    assert len(requests) == count + 1  # The records came from the cache.


@pytest.mark.parametrize("status", [429, 500, 404])
def test_an_unusable_answer_is_an_error_and_never_a_clean_result(status: int) -> None:
    with pytest.raises(VulnerabilityDatabaseError):
        find_vulnerable_packages([JINJA], _osv([], status=status))


def test_a_problem_without_a_repair_says_so() -> None:
    known = FakeVulnerabilities(
        {
            ("jinja2", "2.11.2"): [
                Vulnerability("MAL-1", frozenset(), "Malware", Severity.CRITICAL, None),
            ]
        }
    )
    [finding] = find_vulnerable_packages([JINJA], known)
    assert finding.title.endswith("has 1 known vulnerability")
    assert finding.remediation.startswith("No repaired version")
    assert finding.details is not None and finding.details["fixed_version"] is None


def test_versions_are_ordered_like_releases() -> None:
    ordered = ["1.0.0-rc.1", "1.0", "1.0.0.post1", "1.2", "1.10", "2.0.0-beta", "2.0.0"]
    keys = [version_key(item) for item in ordered]
    assert keys == sorted(keys)
    assert version_key("v1.0.0") == version_key("1.0")


# -- through the API ---------------------------------------------------------


def _problem(fixed: str) -> list[Vulnerability]:
    return [Vulnerability("GHSA-x", frozenset({"CVE-9"}), "Bad", Severity.HIGH, fixed)]


def _open(
    make_settings: Callable[..., Settings],
    known: dict[tuple[str, str], list[Vulnerability]],
) -> tuple[TestClient, FakeVulnerabilities]:
    fake = FakeVulnerabilities(known)
    return SignedInClient(create_app(make_settings(), vulnerabilities=fake)), fake


def _scan(client: TestClient, repo: Path) -> dict:  # type: ignore[type-arg]
    response = client.post("/api/v1/scans?wait=true", json={"target": str(repo)})
    assert response.status_code == 201, response.text
    return response.json()


def _fix(client: TestClient, scan: dict, title: str) -> dict:  # type: ignore[type-arg]
    finding = next(item for item in scan["findings"] if item["title"].startswith(title))
    return client.post(
        "/api/v1/remediations",
        json={"scan_id": scan["id"], "fingerprint": finding["fingerprint"]},
    ).json()


@pytest.mark.parametrize(
    ("name", "text", "package", "expected"),
    [
        (
            "requirements.txt",
            "flask==1.0\nJinja2[i18n]==2.0 # keep\n",
            "jinja2",
            "Jinja2[i18n]==3.1.6 # keep",
        ),
        (
            "package.json",
            '{"dependencies": {\n"jinja2": "^2.0"\n}}\n',
            "jinja2",
            '"jinja2": "^3.1.6"',
        ),
        (
            "pyproject.toml",
            '[project]\nname = "x"\ndependencies = [\n  "zope.x==2.0",\n]\n',
            "zope-x",
            '"zope.x==3.1.6"',
        ),
    ],
)
def test_a_package_fix_is_looked_up_again_before_it_counts_as_verified(
    make_settings: Callable[..., Settings],
    tmp_path: Path,
    name: str,
    text: str,
    package: str,
    expected: str,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / name).write_text(text, encoding="utf-8")
    # flask on another line stays vulnerable. That must not fail this fix.
    known = {(package, "2.0"): _problem("3.1.6"), ("flask", "1.0"): _problem("2.0")}
    client, fake = _open(make_settings, known)
    with client:
        scan = _scan(client, repo)
        fix = _fix(client, scan, package)
        assert f"+{expected}" in fix["patch"].replace("+  ", "+")
        assert fix["title"].startswith(f"{package} 2.0 has 1 known")
        client.post(f"/api/v1/remediations/{fix['id']}/approve")

        fake.down = True
        down = client.post(f"/api/v1/remediations/{fix['id']}/apply").json()
        assert down["status"] == "rolled_back"
        assert "could not be reached" in down["error"]

        fake.down = False
        fix = _fix(client, scan, package)
        client.post(f"/api/v1/remediations/{fix['id']}/approve")
        assert client.post(f"/api/v1/remediations/{fix['id']}/apply").json()["status"] == "verified"


def test_a_new_version_with_problems_of_its_own_is_not_verified(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "requirements.txt").write_text("jinja2==2.0\n", encoding="utf-8")
    client, _ = _open(
        make_settings, {("jinja2", "2.0"): _problem("3.0"), ("jinja2", "3.0"): _problem("4.0")}
    )
    with client:
        fix = _fix(client, _scan(client, repo), "jinja2")
        client.post(f"/api/v1/remediations/{fix['id']}/approve")
        result = client.post(f"/api/v1/remediations/{fix['id']}/apply").json()
    assert result["status"] == "rolled_back"
    assert result["verification"]["remainingFindings"] == ["requirements.txt:1"]


def test_a_lockfile_gets_steps_and_no_patch(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    lock = {"packages": {"node_modules/lodash": {"version": "4.17.15"}}, "pad": "x" * 1_200_000}
    (repo / "package-lock.json").write_text(json.dumps(lock, indent=1), encoding="utf-8")
    client, _ = _open(make_settings, {("lodash", "4.17.15"): _problem("4.17.21")})
    with client:
        scan = _scan(client, repo)  # Larger than the limit for source files.
        assert "package-lock.json is large" in " ".join(scan["coverage"]["notes"])
        fix = _fix(client, scan, "lodash")
        report = client.get(f"/api/v1/scans/{scan['id']}/report?format=markdown").text
    assert fix["patch"] is None
    assert any("package manager" in step for step in fix["manual_steps"])
    assert "[CVE-9](https://osv.dev/vulnerability/GHSA-x)" in report


def test_an_unreachable_database_is_shown_in_the_report(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "requirements.txt").write_text("jinja2==2.0\n", encoding="utf-8")
    client, fake = _open(make_settings, {})
    fake.down = True
    with client:
        scan = _scan(client, repo)
    assert scan["status"] == "completed"
    assert any("could not be reached" in note for note in scan["coverage"]["notes"])
