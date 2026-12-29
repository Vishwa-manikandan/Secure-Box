from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.errors import AppError
from app.main import create_app
from app.manage import reset_password
from tests.conftest import PASSWORD

NEW_PASSWORD = "a different long secret"
ORIGIN = {"Origin": "http://localhost:3000"}


def test_reset_password_replaces_it_and_ends_sessions(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        account = {"email": "kim@example.com", "display_name": "Kim", "password": PASSWORD}
        assert client.post("/api/v1/auth/register", json=account, headers=ORIGIN).status_code == 201

        reset_password(settings, "KIM@example.com", NEW_PASSWORD)

        assert client.get("/api/v1/auth/me").status_code == 401
        for password, expected in ((PASSWORD, 401), (NEW_PASSWORD, 200)):
            login = {"email": "kim@example.com", "password": password}
            answer = client.post("/api/v1/auth/login", json=login, headers=ORIGIN)
            assert answer.status_code == expected


def test_reset_password_refuses_unknown_accounts_and_weak_passwords(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        account = {"email": "kim@example.com", "display_name": "Kim", "password": PASSWORD}
        client.post("/api/v1/auth/register", json=account, headers=ORIGIN)
        with pytest.raises(LookupError):
            reset_password(settings, "nobody@example.com", NEW_PASSWORD)
        with pytest.raises(AppError):
            reset_password(settings, "kim@example.com", "short")
