from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def make_settings(tmp_path: Path) -> Callable[..., Settings]:
    def _make(**overrides: object) -> Settings:
        database = tmp_path / f"securebox-{uuid4().hex}.db"
        values: dict[str, object] = {
            "environment": "test",
            "database_url": f"sqlite+pysqlite:///{database.as_posix()}",
            "scan_roots": [tmp_path],
            "cors_origins": ["http://localhost:3000"],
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
    with TestClient(create_app(settings)) as test_client:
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
