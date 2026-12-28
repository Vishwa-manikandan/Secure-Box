"""Confirming an address and resetting a password by email."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.core.config import Settings
from app.db.models import AccountToken, utcnow
from app.db.session import Database
from app.main import create_app
from tests.conftest import PASSWORD, Outbox, sign_up

NEW = "a much better password"


@pytest.fixture
def outbox() -> Outbox:
    return Outbox()


@pytest.fixture
def mail_settings(make_settings: Callable[..., Settings]) -> Settings:
    return make_settings(smtp_host="mail.test", mail_from="Securebox <no-reply@test.example>")


@pytest.fixture
def mail_client(mail_settings: Settings, outbox: Outbox):  # type: ignore[no-untyped-def]
    with TestClient(create_app(mail_settings, mailer=outbox)) as client:
        yield client


def _forgot(client: TestClient, email: str) -> int:
    return client.post("/api/v1/auth/password/forgot", json={"email": email}).status_code


def _reset(client: TestClient, token: str, password: str = NEW):  # type: ignore[no-untyped-def]
    return client.post("/api/v1/auth/password/reset", json={"token": token, "password": password})


def test_sign_up_sends_a_link_that_confirms_the_address(
    mail_client: TestClient, outbox: Outbox
) -> None:
    sign_up(mail_client)
    assert mail_client.get("/api/v1/auth/me").json()["email_verified_at"] is None
    to, subject, body = outbox.messages[0]
    assert to == "owner@example.com"
    assert "Confirm" in subject
    assert "http://localhost:3000/verify#" in body

    link = {"token": outbox.token()}
    # Also works in another browser, where nobody is signed in.
    mail_client.cookies.clear()
    assert mail_client.post("/api/v1/auth/email/verify", json=link).status_code == 200
    again = mail_client.post("/api/v1/auth/email/verify", json=link)
    assert again.status_code == 400
    assert again.json()["error"]["code"] == "link_invalid"
    login = mail_client.post(
        "/api/v1/auth/login", json={"email": "owner@example.com", "password": PASSWORD}
    )
    assert login.json()["email_verified_at"] is not None


def test_reset_changes_the_password_once_and_ends_every_session(
    mail_client: TestClient, outbox: Outbox
) -> None:
    sign_up(mail_client)
    assert _forgot(mail_client, "OWNER@example.com") == 202
    token = outbox.token()

    assert _reset(mail_client, token, "short").status_code == 422
    stolen = dict(mail_client.cookies)
    assert _reset(mail_client, token).status_code == 204
    assert _reset(mail_client, token).status_code == 400

    mail_client.cookies.update(stolen)
    assert mail_client.get("/api/v1/auth/me").status_code == 401
    bad = {"email": "owner@example.com", "password": PASSWORD}
    assert mail_client.post("/api/v1/auth/login", json=bad).status_code == 401
    good = mail_client.post("/api/v1/auth/login", json={**bad, "password": NEW})
    assert good.status_code == 200
    # Opening the link proved that the address is theirs.
    assert good.json()["email_verified_at"] is not None


def test_nobody_learns_which_addresses_have_an_account(
    mail_client: TestClient, outbox: Outbox
) -> None:
    sign_up(mail_client)
    count = len(outbox.messages)
    known = mail_client.post("/api/v1/auth/password/forgot", json={"email": "owner@example.com"})
    unknown = mail_client.post("/api/v1/auth/password/forgot", json={"email": "no@example.com"})
    assert (known.status_code, known.json()) == (unknown.status_code, unknown.json())
    assert len(outbox.messages) == count + 1


def test_one_address_cannot_be_flooded(mail_client: TestClient, outbox: Outbox) -> None:
    sign_up(mail_client)
    assert {_forgot(mail_client, "owner@example.com") for _ in range(10)} == {202}
    assert sum("password" in subject for _, subject, _ in outbox.messages) == 4
    codes = [mail_client.post("/api/v1/auth/email/send").status_code for _ in range(4)]
    assert codes == [202, 202, 202, 429]


def test_links_expire_and_do_one_thing_only(
    mail_client: TestClient, outbox: Outbox, mail_settings: Settings
) -> None:
    sign_up(mail_client)
    assert _reset(mail_client, outbox.token()).status_code == 400  # A link to confirm.
    _forgot(mail_client, "owner@example.com")
    database = Database(mail_settings.database_url)
    with database.session() as session:
        session.execute(update(AccountToken).values(expires_at=utcnow() - timedelta(seconds=1)))
        stored = session.query(AccountToken).all()
        assert all(outbox.token() not in row.token_hash for row in stored)
    database.dispose()
    assert _reset(mail_client, outbox.token()).status_code == 400


def test_another_site_cannot_ask_for_emails(mail_client: TestClient, outbox: Outbox) -> None:
    sign_up(mail_client)
    count = len(outbox.messages)
    response = mail_client.post(
        "/api/v1/auth/password/forgot",
        json={"email": "owner@example.com"},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403
    assert len(outbox.messages) == count


def test_a_server_without_email_says_so(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        sign_up(client)
        assert client.get("/api/v1/auth/options").json()["email_enabled"] is False
        assert _forgot(client, "owner@example.com") == 503


@pytest.mark.parametrize(
    "values",
    [
        {"smtp_host": "mail.test"},
        {"smtp_host": "mail.test", "mail_from": "a@b.c", "smtp_username": "x"},
    ],
)
def test_incomplete_mail_settings_stop_the_start(
    make_settings: Callable[..., Settings], values: dict[str, str]
) -> None:
    with pytest.raises(ValueError, match=r"must be set|set both"):
        make_settings(**values)


def test_empty_settings_count_as_not_set(make_settings: Callable[..., Settings]) -> None:
    settings = make_settings(smtp_host="", smtp_username="", smtp_password="", mail_from=" ")
    assert settings.email_enabled is False
