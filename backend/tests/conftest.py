import os
import tempfile

# Settings are read on import, so these must be set before the app is loaded.
_folder = tempfile.TemporaryDirectory()
os.environ["SECRET_KEY"] = "test"
os.environ["GITHUB_TOKEN"] = ""
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_folder.name}/test.db"

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c
        for project in c.get("/api/v1/projects/").json():
            c.delete(f"/api/v1/projects/{project['id']}")


@pytest.fixture
def repo(tmp_path):
    folder = tmp_path / "shop"
    folder.mkdir()
    return folder
