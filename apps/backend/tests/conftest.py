from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.core.config import Settings
from app.db.models import Scan
from app.db.session import Database
from app.main import create_app
from app.scanners.dependencies import Vulnerability, VulnerabilityDatabaseError
from app.scanners.packages import PackageRef

ORIGIN = "http://localhost:3000"
PASSWORD = "correct horse battery"


def sign_up(client: TestClient, email: str = "owner@example.com", name: str = "Owner") -> int:
    """Register an account and keep its cookies and CSRF header on the client."""
    client.headers["Origin"] = ORIGIN
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "display_name": name, "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    client.headers["X-CSRF-Token"] = client.cookies["sb_csrf"]
    return int(response.json()["id"])


class FakeVulnerabilities:
    """Stands in for the OSV database: ``{(name, version): [Vulnerability]}``."""

    def __init__(self, known: dict[tuple[str, str], list[Vulnerability]]) -> None:
        self.known = known
        self.down = False

    def lookup(
        self, packages: Iterable[PackageRef]
    ) -> dict[tuple[str, str, str], list[Vulnerability]]:
        if self.down:
            raise VulnerabilityDatabaseError("down")
        return {
            package.key: self.known[package.name, package.version]
            for package in packages
            if (package.name, package.version) in self.known
        }


class Outbox:
    """Keeps emails instead of sending them."""

    def __init__(self) -> None:
        self.messages: list[tuple[str, str, str]] = []

    def send(self, to: str, subject: str, body: str) -> None:
        self.messages.append((to, subject, body))

    def close(self) -> None:
        pass

    def token(self) -> str:
        """The token of the newest link."""
        return self.messages[-1][2].split("#", 1)[1].split()[0]


class SignedInClient(TestClient):
    """A test client that owns an account as soon as the app has started."""

    user_id: int

    def __enter__(self) -> SignedInClient:
        super().__enter__()
        self.user_id = sign_up(self)
        return self


def adopt_scans(settings: Settings, user_id: int) -> None:
    """Give rows that a test wrote directly to the database an owner."""
    database = Database(settings.database_url)
    with database.session() as session:
        session.execute(update(Scan).where(Scan.owner_id.is_(None)).values(owner_id=user_id))
    database.dispose()


@pytest.fixture
def make_settings(tmp_path: Path) -> Callable[..., Settings]:
    def _make(**overrides: object) -> Settings:
        database = tmp_path / f"securebox-{uuid4().hex}.db"
        values: dict[str, object] = {
            "environment": "test",
            "database_url": f"sqlite+pysqlite:///{database.as_posix()}",
            "scan_roots": [tmp_path],
            "local_scan_enabled": True,
            "auth_cookie_path": "/api/v1/auth",
            "projects_root": tmp_path / ".securebox" / "projects",
            "workspace_root": tmp_path / ".securebox" / "workspaces",
            "cors_origins": ["http://localhost:3000"],
            # Tests never use the network. Those about packages inject a lookup.
            "package_check_enabled": False,
            "_env_file": None,
        }
        values.update(overrides)
        return Settings(**values)  # type: ignore[arg-type]

    return _make


@pytest.fixture
def settings(make_settings: Callable[..., Settings]) -> Settings:
    return make_settings()


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with SignedInClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def sample_repo(tmp_path: Path) -> Path:
    root = tmp_path / "sample" / "repo"
    root.mkdir(parents=True)
    (root / "app.py").write_text(
        "import subprocess\n"
        "AWS_ACCESS_KEY_ID = 'AKIAIOSFODNN7EXAMPLE'\n"
        "password = 'Zx9!kLm2#Qp7Rt4v'\n"
        "\n"
        "def run(cmd):\n"
        "    return subprocess.run(cmd, shell=True)\n"
        "\n"
        "eval(user_input)\n",
        encoding="utf-8",
    )
    (root / "README.md").write_text("# sample repository\n", encoding="utf-8")
    (root / "blob.bin").write_bytes(b"\x00\x01\x02\x03")
    ignored = root / "node_modules"
    ignored.mkdir()
    (ignored / "evil.js").write_text("eval(payload)\n", encoding="utf-8")
    return root
