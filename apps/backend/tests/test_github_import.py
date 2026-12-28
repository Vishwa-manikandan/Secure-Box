from __future__ import annotations

import base64
import io
import tarfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import GitHubImportError, ProjectScanActiveError
from app.core.paths import scan_target_key
from app.db.models import ActiveScan, Project, Scan, User
from app.db.session import Database
from app.main import create_app
from app.services.github_import import (
    GitHubClient,
    GitHubImportService,
    parse_repository,
)
from app.services.scans import ScanService
from tests.conftest import SignedInClient


class NullRunner:
    def submit(self, scan_id: str, root: Path) -> None:
        return None

    def run_now(self, scan_id: str, root: Path) -> None:
        return None

    def request_cancel(self, scan_id: str) -> bool:
        return False


def _owner(session: Session, name: str = "owner") -> int:
    user = session.query(User).filter_by(username=name).one_or_none()
    if user is None:
        user = User(username=name, password_hash="!")
        session.add(user)
        session.commit()
    return user.id


def _tarball(files: dict[str, bytes], *, prefix: str = "owner-repo-abc123") -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for name, content in files.items():
            info = tarfile.TarInfo(f"{prefix}/{name}")
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
    return buffer.getvalue()


def _fake_transport(state: dict[str, object]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        state["last_auth"] = request.headers.get("authorization")
        path = request.url.path
        if path == "/repos/owner/repo":
            return httpx.Response(
                200,
                json={"full_name": "owner/repo", "default_branch": state["branch"]},
            )
        if path.startswith("/repos/owner/repo/commits/"):
            return httpx.Response(200, json={"sha": state["sha"]})
        if path.startswith("/repos/owner/repo/tarball/"):
            return httpx.Response(
                200,
                content=state["tarball"],
                headers={"content-type": "application/x-gzip"},
            )
        if path.startswith("/repos/owner/repo/git/trees/") and "tree" in state:
            return httpx.Response(200, json=state["tree"])
        if path.startswith("/repos/owner/repo/git/blobs/") and "blob" in state:
            content = base64.encodebytes(state["blob"]).decode()
            return httpx.Response(200, json={"content": content, "encoding": "base64"})
        if path == "/repos/owner/missing":
            return httpx.Response(404, json={"message": "Not Found"})
        return httpx.Response(404, json={"message": "Not Found"})

    return httpx.MockTransport(handler)


@pytest.fixture
def github_settings(make_settings: Callable[..., Settings], tmp_path: Path) -> Settings:
    return make_settings(
        github_enabled=True,
        github_credentials_key=Fernet.generate_key().decode(),
        projects_root=tmp_path / "projects",
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("owner/repo", ("owner", "repo")),
        ("https://github.com/owner/repo", ("owner", "repo")),
        ("https://github.com/owner/repo.git", ("owner", "repo")),
        ("git@github.com:owner/repo.git", ("owner", "repo")),
    ],
)
def test_parse_repository_accepts_github_forms(value: str, expected: tuple[str, str]) -> None:
    assert parse_repository(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "",
        "owner",
        "owner/repo/extra",
        "https://gitlab.com/owner/repo",
        "owner/../repo",
        "owner/re po",
    ],
)
def test_parse_repository_rejects_invalid_values(value: str) -> None:
    with pytest.raises(GitHubImportError):
        parse_repository(value)


def test_import_writes_a_managed_copy(github_settings: Settings) -> None:
    state = {
        "branch": "main",
        "sha": "a" * 40,
        "tarball": _tarball(
            {
                "app.py": b"AWS_ACCESS_KEY_ID = 'AKIAIOSFODNN7EXAMPLE'\n",
                "README.md": b"# demo\n",
            }
        ),
    }
    client = GitHubClient(github_settings, transport=_fake_transport(state))
    database = Database(github_settings.database_url)
    database.create_all()
    with database.session() as session:
        service = GitHubImportService(
            session, github_settings, owner_id=_owner(session), client=client
        )
        project, snapshot, scan = service.import_repository("owner/repo", scan=False)

        assert scan is None
        assert project.source_type == "github"
        assert project.external_id == "owner/repo"
        assert project.last_commit_sha == "a" * 40
        assert project.last_synced_at is not None
        assert snapshot.full_name == "owner/repo"
        assert snapshot.files == 2
        stored = Path(project.repository_path)
        assert stored.is_dir()
        assert stored.is_relative_to(github_settings.resolved_projects_root)
        assert "AKIA" in (stored / "app.py").read_text(encoding="utf-8")
        assert session.query(Project).count() == 1
    database.dispose()


def test_sync_replaces_the_managed_copy(github_settings: Settings) -> None:
    state = {
        "branch": "main",
        "sha": "b" * 40,
        "tarball": _tarball({"old.py": b"value = 1\n"}),
    }
    client = GitHubClient(github_settings, transport=_fake_transport(state))
    database = Database(github_settings.database_url)
    database.create_all()
    with database.session() as session:
        service = GitHubImportService(
            session, github_settings, owner_id=_owner(session), client=client
        )
        project, _, _ = service.import_repository("owner/repo", scan=False)
        stored = Path(project.repository_path)
        assert (stored / "old.py").exists()

        state["sha"] = "c" * 40
        state["tarball"] = _tarball({"new.py": b"value = 2\n"})
        project, snapshot, _ = service.sync(project.id, scan=False)

        assert project.last_commit_sha == "c" * 40
        assert snapshot.files == 1
        assert not (stored / "old.py").exists()
        assert (stored / "new.py").read_text(encoding="utf-8") == "value = 2\n"
        assert project.last_sync_error is None
    database.dispose()


def test_files_that_github_leaves_out_are_fetched_and_the_rest_is_named(
    github_settings: Settings,
) -> None:
    def blob(path: str, mode: str = "100644", sha: str = "e" * 40) -> dict[str, object]:
        return {"path": path, "type": "blob", "mode": mode, "sha": sha, "size": 20}

    state = {
        "branch": "main",
        "sha": "a" * 40,
        "tarball": _tarball({"app.py": b"value = 1\n"}),
        "blob": b"KEY = 'hidden'\n",
        "tree": {
            "truncated": False,
            "tree": [
                blob("app.py"),
                blob("tests/secret.py"),
                blob("../outside.py"),
                blob("link", mode="120000"),
                blob("broken.py", sha="not a hash"),
                {"path": "lib", "type": "commit", "mode": "160000", "sha": "f" * 40},
            ],
        },
    }
    client = GitHubClient(github_settings, transport=_fake_transport(state))
    database = Database(github_settings.database_url)
    database.create_all()
    with database.session() as session:
        service = GitHubImportService(
            session, github_settings, owner_id=_owner(session), client=client
        )
        project, snapshot, _ = service.import_repository("owner/repo", scan=False)
        stored = Path(project.repository_path)
        assert (stored / "tests" / "secret.py").read_bytes() == b"KEY = 'hidden'\n"
        assert not (stored / "link").exists()
        assert not (stored.parent / "outside.py").exists()
        assert snapshot.files == 2
        assert project.import_note is not None
        assert "1 files out" in project.import_note
        assert "submodules" in project.import_note
    database.dispose()


def test_import_starts_a_scan(github_settings: Settings) -> None:
    state = {
        "branch": "main",
        "sha": "d" * 40,
        "tarball": _tarball({"app.py": b"eval(payload)\n"}),
    }
    client = GitHubClient(github_settings, transport=_fake_transport(state))
    database = Database(github_settings.database_url)
    database.create_all()
    with database.session() as session:
        owner_id = _owner(session)
        service = GitHubImportService(
            session,
            github_settings,
            owner_id=owner_id,
            client=client,
            scan_service=ScanService(session, github_settings, NullRunner(), owner_id=owner_id),
        )
        project, _, scan = service.import_repository("owner/repo")
        assert scan is not None
        assert scan.project_id == project.id
        assert scan.commit_sha == "d" * 40
        assert scan.branch == "main"
    database.dispose()


def test_unsafe_archive_paths_are_rejected(github_settings: Settings) -> None:
    state = {
        "branch": "main",
        "sha": "e" * 40,
        "tarball": _tarball({"../escape.py": b"value = 1\n"}),
    }
    client = GitHubClient(github_settings, transport=_fake_transport(state))
    database = Database(github_settings.database_url)
    database.create_all()
    with database.session() as session:
        service = GitHubImportService(
            session, github_settings, owner_id=_owner(session), client=client
        )
        with pytest.raises(GitHubImportError):
            service.import_repository("owner/repo", scan=False)
        assert session.query(Project).count() == 0
    database.dispose()


def test_archive_links_are_skipped(github_settings: Settings) -> None:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        info = tarfile.TarInfo("owner-repo-abc/link")
        info.type = tarfile.SYMTYPE
        info.linkname = "/etc/passwd"
        archive.addfile(info)
        content = b"value = 1\n"
        file_info = tarfile.TarInfo("owner-repo-abc/app.py")
        file_info.size = len(content)
        archive.addfile(file_info, io.BytesIO(content))
    state = {"branch": "main", "sha": "f" * 40, "tarball": buffer.getvalue()}
    client = GitHubClient(github_settings, transport=_fake_transport(state))
    database = Database(github_settings.database_url)
    database.create_all()
    with database.session() as session:
        service = GitHubImportService(
            session, github_settings, owner_id=_owner(session), client=client
        )
        project, snapshot, _ = service.import_repository("owner/repo", scan=False)
        assert snapshot.files == 1
        assert not (Path(project.repository_path) / "link").exists()
    database.dispose()


def test_import_api_and_sync_round_trip(github_settings: Settings, tmp_path: Path) -> None:
    state = {
        "branch": "main",
        "sha": "1" * 40,
        "tarball": _tarball({"app.py": b"eval(payload)\n"}),
        "last_auth": None,
    }
    app = create_app(github_settings)
    app.state.github_client = GitHubClient(github_settings, transport=_fake_transport(state))
    with SignedInClient(app) as client:
        created = client.post(
            "/api/v1/projects/import",
            json={"repository": "https://github.com/owner/repo", "scan": False},
        )
        assert created.status_code == 201, created.text
        body = created.json()
        assert body["project"]["external_id"] == "owner/repo"
        assert body["project"]["last_commit_sha"] == "1" * 40
        assert body["repository"]["files"] == 1
        assert body["scan"] is None
        project_id = body["project"]["id"]

        listed = client.get("/api/v1/projects").json()
        assert listed["total"] == 1
        assert listed["items"][0]["id"] == project_id
        assert client.get(f"/api/v1/projects/{project_id}").status_code == 200
        assert client.get("/api/v1/projects/9999").status_code == 404

        state["tarball"] = _tarball({"app.py": b"value = 1\n"})
        state["sha"] = "2" * 40
        synced = client.post(f"/api/v1/projects/{project_id}/sync", json={"scan": False})
        assert synced.status_code == 200, synced.text
        assert synced.json()["project"]["last_commit_sha"] == "2" * 40
    assert state["last_auth"] is None


def test_import_token_is_sent_but_never_returned(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    settings = make_settings(
        github_enabled=True,
        github_credentials_key=Fernet.generate_key().decode(),
        projects_root=tmp_path / "projects",
        github_token="ghp_thisIsASecretTokenValue1234567890",
    )
    state = {
        "branch": "main",
        "sha": "3" * 40,
        "tarball": _tarball({"app.py": b"value = 1\n"}),
        "last_auth": None,
    }
    app = create_app(settings)
    app.state.github_client = GitHubClient(settings, transport=_fake_transport(state))
    with SignedInClient(app) as client:
        created = client.post(
            "/api/v1/projects/import", json={"repository": "owner/repo", "scan": False}
        )
        assert created.status_code == 201, created.text
        assert "ghp_thisIsASecretTokenValue1234567890" not in created.text
    assert state["last_auth"] == "Bearer ghp_thisIsASecretTokenValue1234567890"


def test_import_can_be_disabled(make_settings: Callable[..., Settings], tmp_path: Path) -> None:
    settings = make_settings(projects_root=tmp_path / "projects", github_enabled=False)
    with SignedInClient(create_app(settings)) as client:
        response = client.post(
            "/api/v1/projects/import", json={"repository": "owner/repo", "scan": False}
        )
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "github_disabled"


def test_unknown_repository_returns_404(github_settings: Settings) -> None:
    state = {"branch": "main", "sha": "4" * 40, "tarball": b""}
    client = GitHubClient(github_settings, transport=_fake_transport(state))
    database = Database(github_settings.database_url)
    database.create_all()
    with database.session() as session:
        service = GitHubImportService(
            session, github_settings, owner_id=_owner(session), client=client
        )
        from app.core.errors import GitHubRepositoryNotFoundError

        with pytest.raises(GitHubRepositoryNotFoundError):
            service.import_repository("owner/missing", scan=False)
    database.dispose()


def _seed_active_scan(
    session: Session, target: Path, *, status: str = "queued", project_id: int | None = None
) -> str:
    scan_id = str(uuid4())
    now = datetime.now(UTC)
    session.add(
        Scan(
            id=scan_id,
            target=str(target),
            target_name=target.name,
            status=status,
            project_id=project_id,
            created_at=now,
            queued_at=now,
        )
    )
    session.flush()
    session.add(ActiveScan(target_key=scan_target_key(target), scan_id=scan_id))
    session.commit()
    return scan_id


def test_sync_is_blocked_while_a_scan_of_the_target_is_active(
    github_settings: Settings,
) -> None:
    state = {
        "branch": "main",
        "sha": "5" * 40,
        "tarball": _tarball({"old.py": b"value = 1\n"}),
    }
    client = GitHubClient(github_settings, transport=_fake_transport(state))
    database = Database(github_settings.database_url)
    database.create_all()
    with database.session() as session:
        service = GitHubImportService(
            session, github_settings, owner_id=_owner(session), client=client
        )
        project, _, _ = service.import_repository("owner/repo", scan=False)
        stored = Path(project.repository_path)
        scan_id = _seed_active_scan(session, stored)

        state["sha"] = "6" * 40
        state["tarball"] = _tarball({"new.py": b"value = 2\n"})
        with pytest.raises(ProjectScanActiveError) as excinfo:
            service.sync(project.id, scan=False)

        assert excinfo.value.details == {"scanId": scan_id}
        assert (stored / "old.py").exists()
        assert not (stored / "new.py").exists()
        assert project.last_commit_sha == "5" * 40
        assert project.last_sync_error is None
    database.dispose()


def test_sync_is_blocked_by_a_running_scan_of_the_project(
    github_settings: Settings,
) -> None:
    state = {
        "branch": "main",
        "sha": "7" * 40,
        "tarball": _tarball({"old.py": b"value = 1\n"}),
    }
    client = GitHubClient(github_settings, transport=_fake_transport(state))
    database = Database(github_settings.database_url)
    database.create_all()
    with database.session() as session:
        service = GitHubImportService(
            session, github_settings, owner_id=_owner(session), client=client
        )
        project, _, _ = service.import_repository("owner/repo", scan=False)
        else_where = project.repository_path + "-other"
        scan_id = _seed_active_scan(
            session, Path(else_where), status="running", project_id=project.id
        )

        with pytest.raises(ProjectScanActiveError) as excinfo:
            service.sync(project.id, scan=False)
        assert excinfo.value.details == {"scanId": scan_id}
    database.dispose()


def test_import_is_blocked_while_a_scan_of_the_target_is_active(
    github_settings: Settings,
) -> None:
    root = github_settings.resolved_projects_root
    destination = (root / "u1" / "github" / "owner" / "repo").resolve()
    destination.mkdir(parents=True)
    state = {
        "branch": "main",
        "sha": "8" * 40,
        "tarball": _tarball({"app.py": b"value = 1\n"}),
    }
    client = GitHubClient(github_settings, transport=_fake_transport(state))
    database = Database(github_settings.database_url)
    database.create_all()
    with database.session() as session:
        scan_id = _seed_active_scan(session, destination)
        service = GitHubImportService(
            session, github_settings, owner_id=_owner(session), client=client
        )
        with pytest.raises(ProjectScanActiveError) as excinfo:
            service.import_repository("owner/repo", scan=False)
        assert excinfo.value.details == {"scanId": scan_id}
        assert session.query(Project).count() == 0
    database.dispose()


def test_sync_api_returns_409_while_a_scan_is_active(
    github_settings: Settings,
) -> None:
    state = {
        "branch": "main",
        "sha": "9" * 40,
        "tarball": _tarball({"app.py": b"value = 1\n"}),
    }
    app = create_app(github_settings)
    app.state.github_client = GitHubClient(github_settings, transport=_fake_transport(state))
    with SignedInClient(app) as client:
        created = client.post(
            "/api/v1/projects/import", json={"repository": "owner/repo", "scan": False}
        )
        assert created.status_code == 201, created.text
        body = created.json()
        project_id = body["project"]["id"]

        database = Database(github_settings.database_url)
        with database.session() as session:
            project = session.get(Project, project_id)
            assert project is not None
            scan_id = _seed_active_scan(session, Path(project.repository_path))
        database.dispose()

        blocked = client.post(f"/api/v1/projects/{project_id}/sync", json={"scan": False})
        assert blocked.status_code == 409, blocked.text
        error = blocked.json()["error"]
        assert error["code"] == "project_scan_in_progress"
        assert error["details"]["scanId"] == scan_id
