import io
import tarfile
import tempfile

import httpx
import pytest

from app.core.config import settings
from app.integrations.github import snapshot
from app.integrations.github.client import GitHubClient, parse_repository
from test_detector import AWS_KEY
from test_scan_flow import API, scan

SHA = "c0ffee1" + "0" * 33


def archive(files, links=()):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as tar:
        for name, content in files.items():
            info = tarfile.TarInfo(f"acme-shop-{SHA}/{name}")
            info.size = len(content)
            tar.addfile(info, io.BytesIO(content.encode()))
        for name, target in links:
            info = tarfile.TarInfo(f"acme-shop-{SHA}/{name}")
            info.type, info.linkname = tarfile.SYMTYPE, target
            tar.addfile(info)
    return data.getvalue()


@pytest.fixture
def github(monkeypatch):
    """A stand-in for GitHub holding one repository, Acme/Shop."""
    state = {"files": {"a.py": "x = 1\n"}, "links": [], "extra_tree": {}, "status": 200, "headers": {}, "requests": []}

    def answer(request):
        state["requests"].append(request)
        if request.url.host == "codeload.github.com":
            return httpx.Response(200, stream=httpx.ByteStream(archive(state["files"], state["links"])))
        if state["status"] != 200:
            return httpx.Response(state["status"], headers=state["headers"], json={})
        path = request.url.path.lower()
        if path == "/user/repos":
            return httpx.Response(200, json=[{"full_name": "Acme/Shop"}])
        if path == "/repos/acme/shop":
            return httpx.Response(200, json={"full_name": "Acme/Shop"})
        if path.endswith("/commits/head"):
            return httpx.Response(200, text=SHA)
        if "/git/trees/" in path:
            tree = {**dict.fromkeys(state["files"], "blob"), **{n: "blob" for n, _ in state["links"]}, **state["extra_tree"]}
            return httpx.Response(200, json={"truncated": False, "tree": [{"path": p, "type": t} for p, t in tree.items()]})
        if "/tarball/" in path:
            return httpx.Response(302, headers={"location": "https://codeload.github.com/x"})
        return httpx.Response(404, json={})

    monkeypatch.setattr(GitHubClient, "transport", httpx.MockTransport(answer))
    return state


def add(client, repository="acme/shop"):
    return client.post(f"{API}/projects/", json={"source_type": "github", "repository_path": repository})


@pytest.mark.parametrize("value", [
    "acme/shop", " acme/shop ", "https://github.com/acme/shop", "https://github.com/acme/shop.git",
    "github.com/acme/shop/", "git@github.com:acme/shop.git",
])
def test_accepts_the_usual_ways_to_name_a_repository(value):
    assert parse_repository(value) == "acme/shop"


@pytest.mark.parametrize("value", ["shop", "acme/..", "https://evil.test/acme/shop", "acme/shop/../x", "acme/shop?x=1", ""])
def test_rejects_anything_else(value):
    with pytest.raises(ValueError):
        parse_repository(value)


def test_scans_the_latest_commit(client, github, monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    github["files"] = {"src/aws.py": f'\nkey = "{AWS_KEY}"\n', "README.md": "hi"}
    project = add(client, "https://github.com/acme/shop").json()
    assert (project["name"], project["repository_path"]) == ("Shop", "Acme/Shop")
    assert add(client, "ACME/shop").status_code == 409

    result = scan(client, project["id"])
    assert result["status"] == "completed"
    assert "2 of 2 files" in result["summary"] and "c0ffee1" in result["summary"]
    [finding] = client.get(f"{API}/findings/").json()
    assert (finding["file_path"], finding["line_number"]) == ("src/aws.py", 2)
    assert list(tmp_path.iterdir()) == []


def test_reports_what_the_download_does_not_contain(client, github):
    github["links"] = [("passwd", "/etc/passwd")]
    github["extra_tree"] = {"hidden.env": "blob", "vendor/lib": "commit"}
    github["files"]["big.txt"] = "a" * (5 * 1024 * 1024 + 1)
    result = scan(client, add(client).json()["id"])
    assert result["status"] == "completed"
    assert "1 of 5 files" in result["summary"]
    for reason in ("1 link", "1 over 5 MB", "1 submodule", "1 left out of GitHub's download"):
        assert reason in result["summary"]


def test_a_path_out_of_the_folder_fails_the_scan(client, github):
    github["files"] = {"../../escape.txt": "x"}
    result = scan(client, add(client).json()["id"])
    assert result["status"] == "failed" and "unpacked" in result["summary"]


def test_oversized_repositories_fail_the_scan(client, github, monkeypatch):
    project_id = add(client).json()["id"]
    monkeypatch.setattr(snapshot, "MAX_UNPACKED_BYTES", 2)
    assert "too large" in scan(client, project_id)["summary"]
    monkeypatch.setattr(GitHubClient, "MAX_DOWNLOAD_BYTES", 2)
    assert "too large" in scan(client, project_id)["summary"]


@pytest.mark.parametrize("status, headers, message", [
    (401, {}, "did not accept"),
    (404, {}, "private repository needs"),
    (403, {"x-ratelimit-remaining": "0"}, "limit"),
    (500, {}, "500"),
])
def test_explains_github_errors(client, github, status, headers, message):
    project_id = add(client).json()["id"]
    github.update(status=status, headers=headers)
    result = scan(client, project_id)
    assert result["status"] == "failed" and message in result["summary"]
    refused = add(client, "acme/other")
    assert refused.status_code == 422 and message in refused.json()["detail"]


def test_token_goes_to_the_api_but_not_to_the_download_host(client, github, monkeypatch):
    assert client.get(f"{API}/github/repos").json() == []
    monkeypatch.setattr(settings, "GITHUB_TOKEN", "t0ken")
    assert client.get(f"{API}/github/repos").json() == ["Acme/Shop"]
    project = add(client)
    scan(client, project.json()["id"])
    sent = {r.url.host: r.headers.get("authorization") for r in github["requests"]}
    assert sent == {"api.github.com": "Bearer t0ken", "codeload.github.com": None}
    assert "t0ken" not in project.text
