from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.api.deps import get_principal
from app.core.config import Settings
from app.main import create_app
from tests.conftest import ORIGIN, PASSWORD, SignedInClient, sign_up

PUBLIC = {
    "/api/v1/health",
    "/api/v1/auth/options",
    "/api/v1/auth/register",
    "/api/v1/auth/login",
    "/api/v1/auth/email/verify",
    "/api/v1/auth/password/forgot",
    "/api/v1/auth/password/reset",
    "/api/v1/auth/refresh",
}


@pytest.fixture
def anonymous(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))


def _uses_principal(dependant: object) -> bool:
    return any(
        child.call is get_principal or _uses_principal(child)
        for child in dependant.dependencies  # type: ignore[attr-defined]
    )


def _api_routes(routes: list[object]) -> list[APIRoute]:
    found: list[APIRoute] = []
    for route in routes:
        if isinstance(route, APIRoute):
            found.append(route)
        else:
            found.extend(_api_routes(list(getattr(route, "routes", None) or [])))
    return found


def test_every_data_route_requires_an_account() -> None:
    from app.api.router import api_router

    routes = _api_routes(list(api_router.routes))
    if not routes:  # newer FastAPI keeps included routers as nested objects
        from app.api.routes import (
            auth,
            github,
            health,
            overview,
            projects,
            remediations,
            reports,
            rules,
            scans,
        )

        modules = (
            auth,
            github,
            health,
            overview,
            projects,
            remediations,
            reports,
            rules,
            scans,
        )
        routes = [route for module in modules for route in _api_routes(module.router.routes)]
    assert len(routes) > 25
    open_routes = {
        f"/api/v1{route.path}" for route in routes if not _uses_principal(route.dependant)
    }
    assert open_routes == PUBLIC


def test_register_sign_out_and_sign_in(anonymous: TestClient) -> None:
    with anonymous as client:
        assert client.get("/api/v1/auth/me").status_code == 401
        sign_up(client, "Mona@Example.com", "Mona")
        me = client.get("/api/v1/auth/me").json()
        assert me["email"] == "mona@example.com"
        assert me["display_name"] == "Mona"
        assert "password_hash" not in me

        old_access = client.cookies["sb_access"]
        assert client.post("/api/v1/auth/logout").status_code == 204
        client.cookies.set("sb_access", old_access)
        assert client.get("/api/v1/auth/me").status_code == 401
        client.cookies.clear()

        wrong = client.post(
            "/api/v1/auth/login", json={"email": "mona@example.com", "password": "wrong"}
        )
        unknown = client.post(
            "/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong"}
        )
        assert wrong.status_code == unknown.status_code == 401
        assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]

        good = client.post(
            "/api/v1/auth/login", json={"email": "MONA@example.com", "password": PASSWORD}
        )
        assert good.status_code == 200
        assert client.get("/api/v1/auth/me").status_code == 200


def test_registration_rules(anonymous: TestClient, make_settings: Callable[..., Settings]) -> None:
    body = {"email": "a@example.com", "display_name": "A", "password": "short"}
    with anonymous as client:
        client.headers["Origin"] = ORIGIN
        weak = client.post("/api/v1/auth/register", json=body)
        assert weak.status_code == 422
        assert "at least 12 characters" in weak.json()["error"]["message"]
        invalid = client.post(
            "/api/v1/auth/register", json={**body, "email": "nope", "password": PASSWORD}
        )
        assert invalid.status_code == 422
        sign_up(client, "a@example.com")
        again = client.post("/api/v1/auth/register", json={**body, "password": PASSWORD})
        assert again.status_code == 409

    with TestClient(create_app(make_settings(registration_enabled=False))) as closed:
        closed.headers["Origin"] = ORIGIN
        response = closed.post("/api/v1/auth/register", json={**body, "password": PASSWORD})
        assert response.status_code == 403


def test_repeated_failures_are_throttled(make_settings: Callable[..., Settings]) -> None:
    with SignedInClient(create_app(make_settings(login_max_failures=3))) as client:
        bad = {"email": "owner@example.com", "password": "wrong"}
        codes = [client.post("/api/v1/auth/login", json=bad).status_code for _ in range(4)]
        assert codes == [401, 401, 401, 429]
        correct = client.post("/api/v1/auth/login", json={**bad, "password": PASSWORD})
        assert correct.status_code == 429


def test_changes_need_the_csrf_header_and_origin(client: TestClient) -> None:
    body = {"display_name": "New"}
    token = client.headers.pop("X-CSRF-Token")
    assert client.patch("/api/v1/auth/me", json=body).status_code == 403
    client.headers["X-CSRF-Token"] = token
    evil = client.patch("/api/v1/auth/me", json=body, headers={"Origin": "https://evil.example"})
    assert evil.status_code == 403
    assert client.patch("/api/v1/auth/me", json=body).json()["display_name"] == "New"
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": PASSWORD},
        headers={"Origin": "https://evil.example"},
    )
    assert login.status_code == 403


def test_refresh_rotates_and_reuse_ends_the_session(client: TestClient) -> None:
    first = client.cookies["sb_refresh"]
    rotated = client.post("/api/v1/auth/refresh")
    assert rotated.status_code == 200, rotated.text
    assert client.cookies["sb_refresh"] != first
    client.headers["X-CSRF-Token"] = client.cookies["sb_csrf"]
    assert client.get("/api/v1/auth/me").status_code == 200

    for cookie in [c for c in client.cookies.jar if c.name == "sb_refresh"]:
        cookie.value = first
    assert client.post("/api/v1/auth/refresh").status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401


def test_password_change_signs_out_other_devices(settings: Settings) -> None:
    app = create_app(settings)
    with SignedInClient(app) as laptop:
        phone = TestClient(app)
        phone.headers["Origin"] = ORIGIN
        phone.post("/api/v1/auth/login", json={"email": "owner@example.com", "password": PASSWORD})
        assert phone.get("/api/v1/auth/me").status_code == 200

        change = {"current_password": "wrong", "new_password": "another long password"}
        assert laptop.post("/api/v1/auth/password", json=change).status_code == 401
        change["current_password"] = PASSWORD
        assert laptop.post("/api/v1/auth/password", json=change).status_code == 200
        assert laptop.get("/api/v1/auth/me").status_code == 200
        assert phone.get("/api/v1/auth/me").status_code == 401


def test_users_cannot_see_or_touch_each_other(settings: Settings, sample_repo: Path) -> None:
    app = create_app(settings)
    with SignedInClient(app) as alice:
        scan = alice.post(
            "/api/v1/scans", params={"wait": "true"}, json={"target": str(sample_repo)}
        ).json()
        finding = next(f for f in scan["findings"] if f["rule_id"] == "SEC-PY-004")
        fix = alice.post(
            "/api/v1/remediations",
            json={"scan_id": scan["id"], "fingerprint": finding["fingerprint"]},
        ).json()

        bob = TestClient(app)
        sign_up(bob, "bob@example.com", "Bob")
        for path in (
            f"/scans/{scan['id']}",
            f"/scans/{scan['id']}/report",
            f"/scans/{scan['id']}/sarif",
            f"/scans/{scan['id']}/compare",
            f"/remediations/{fix['id']}",
        ):
            assert bob.get(f"/api/v1{path}").status_code == 404, path
        for path in (
            f"/scans/{scan['id']}/cancel",
            f"/remediations/{fix['id']}/approve",
            f"/remediations/{fix['id']}/apply",
            f"/remediations/{fix['id']}/rollback",
        ):
            assert bob.post(f"/api/v1{path}").status_code == 404, path
        stolen = bob.post(
            "/api/v1/remediations",
            json={"scan_id": scan["id"], "fingerprint": finding["fingerprint"]},
        )
        assert stolen.status_code == 404
        assert bob.get("/api/v1/scans").json()["total"] == 0
        assert bob.get("/api/v1/remediations").json()["total"] == 0
        assert bob.get("/api/v1/overview").json()["open_total"] == 0
        assert alice.get("/api/v1/scans").json()["total"] == 1


def test_server_folders_are_off_by_default_and_never_reach_stored_code(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    with SignedInClient(create_app(make_settings(local_scan_enabled=False))) as client:
        response = client.post("/api/v1/scans", json={"target": str(tmp_path)})
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "local_scan_disabled"

    settings = make_settings()
    other = settings.resolved_projects_root / "u99" / "uploads" / "x"
    other.mkdir(parents=True)
    with SignedInClient(create_app(settings)) as client:
        response = client.post("/api/v1/scans", json={"target": str(other)})
        assert response.status_code == 400


def test_github_token_is_stored_encrypted_and_never_returned(
    make_settings: Callable[..., Settings],
) -> None:
    import httpx

    token = "ghp_personalTokenValue1234567890"

    def handler(request: httpx.Request) -> httpx.Response:
        if request.headers.get("authorization") != f"Bearer {token}":
            return httpx.Response(401, json={"message": "Bad credentials"})
        return httpx.Response(200, json={"login": "mona"})

    settings = make_settings(github_credentials_key=Fernet.generate_key().decode())
    app = create_app(settings)
    app.state.github_transport = httpx.MockTransport(handler)
    with SignedInClient(app) as client:
        assert client.get("/api/v1/github/connection").json()["connected"] is False
        bad = client.put("/api/v1/github/connection", json={"token": "ghp_wrong_token"})
        assert bad.status_code == 400
        good = client.put("/api/v1/github/connection", json={"token": token})
        assert good.json() == {"connected": True, "login": "mona", "available": True}
        assert token not in client.get("/api/v1/github/connection").text
        database = Path(settings.database_url.split("///", 1)[1])
        assert token.encode() not in database.read_bytes()
        assert client.delete("/api/v1/github/connection").status_code == 204
        assert client.get("/api/v1/github/connection").json()["connected"] is False


def test_account_deletion_removes_everything(client: TestClient) -> None:
    assert (
        client.request("DELETE", "/api/v1/auth/me", json={"password": "wrong"}).status_code == 401
    )
    assert (
        client.request("DELETE", "/api/v1/auth/me", json={"password": PASSWORD}).status_code == 204
    )
    login = client.post(
        "/api/v1/auth/login", json={"email": "owner@example.com", "password": PASSWORD}
    )
    assert login.status_code == 401
