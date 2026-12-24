import json
import os

import httpx
import pytest

from app.integrations.github.client import GitHubClient, GitHubError
from test_detector import AWS_KEY

API = "/api/v1"


def add(client, folder, name="shop"):
    return client.post(f"{API}/projects/", json={"name": name, "repository_path": str(folder)})


def scan(client, project_id):
    # The test client returns once background work has finished.
    created = client.post(f"{API}/scans/", json={"project_id": project_id})
    assert created.status_code == 202
    return client.get(f"{API}/scans/{created.json()['id']}").json()


def test_scan_reports_findings_and_coverage(client, repo):
    (repo / "src").mkdir()
    (repo / "src" / "aws.py").write_text(f'import os\nkey = "{AWS_KEY}"\n')
    (repo / "logo.png").write_bytes(b"\x89PNG\x00\x00")
    (repo / "node_modules").mkdir()
    (repo / "node_modules" / "x.js").write_text(f'k = "{AWS_KEY}"')

    result = scan(client, add(client, repo).json()["id"])
    assert result["status"] == "completed"
    assert result["coverage"] == 0.5
    assert result["completed_at"].endswith("Z")
    assert "1 of 2 files" in result["summary"]
    assert "1 binary" in result["summary"] and "node_modules" in result["summary"]

    [finding] = client.get(f"{API}/findings/").json()
    assert (finding["file_path"], finding["line_number"]) == ("src/aws.py", 2)
    assert (finding["severity"], finding["status"]) == ("CRITICAL", "open")
    assert AWS_KEY not in json.dumps(finding)

    for format in ("json", "md", "sarif"):
        report = client.get(f"{API}/reports/{result['id']}/{format}")
        assert report.status_code == 200
        assert "src/aws.py" in report.text and AWS_KEY not in report.text
    assert client.get(f"{API}/reports/{result['id']}/pdf").status_code == 422


def test_findings_come_from_the_latest_completed_scan(client, repo):
    leak = repo / "aws.py"
    leak.write_text(AWS_KEY)
    project_id = add(client, repo).json()["id"]
    scan(client, project_id)
    scan(client, project_id)
    assert len(client.get(f"{API}/findings/").json()) == 1
    leak.write_text("clean")
    scan(client, project_id)
    assert client.get(f"{API}/findings/").json() == []


def test_links_out_of_the_repository_are_not_followed(client, repo, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private.txt").write_text(AWS_KEY)
    (repo / "file").symlink_to(outside / "private.txt")
    (repo / "folder").symlink_to(outside)
    os.mkfifo(repo / "pipe")
    result = scan(client, add(client, repo).json()["id"])
    assert client.get(f"{API}/findings/").json() == []
    assert "2 link" in result["summary"]


def test_missing_folder_fails_the_scan(client, repo):
    project_id = add(client, repo).json()["id"]
    repo.rmdir()
    result = scan(client, project_id)
    assert result["status"] == "failed"
    assert "no longer exists" in result["summary"]
    assert client.get(f"{API}/reports/{result['id']}/md").status_code == 409


def test_project_lifecycle(client, repo, tmp_path):
    project = add(client, repo).json()
    url = f"{API}/projects/{project['id']}"
    assert add(client, repo).status_code == 409
    assert add(client, tmp_path / "missing").status_code == 422
    assert add(client, "relative/path").status_code == 422
    assert client.patch(url, json={"name": "store"}).json()["name"] == "store"
    scan(client, project["id"])
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404
    assert client.get(f"{API}/scans/").json() == []
    assert client.post(f"{API}/scans/", json={"project_id": 999}).status_code == 404


@pytest.mark.parametrize("status, body", [(200, [{"full_name": "a/b", "private": True, "default_branch": "main", "x": 1}]), (401, {})])
def test_github_client(status, body):
    import asyncio

    transport = httpx.MockTransport(lambda request: httpx.Response(status, json=body))
    call = GitHubClient("t", transport).list_repositories()
    if status == 200:
        assert asyncio.run(call) == [{"full_name": "a/b", "private": True, "default_branch": "main"}]
    else:
        with pytest.raises(GitHubError):
            asyncio.run(call)
