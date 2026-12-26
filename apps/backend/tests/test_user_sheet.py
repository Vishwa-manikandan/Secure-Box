from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qs, unquote

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app import manage
from app.core.config import Settings
from app.db.models import Project, Scan, User, utcnow
from app.db.session import Database
from app.main import create_app
from app.services import user_sheet
from app.services.user_sheet import (
    HEADER,
    GoogleSheet,
    Row,
    SheetError,
    UserSheetSync,
    load_service_account,
    user_rows,
)
from tests.conftest import ORIGIN, PASSWORD, sign_up

SHEET_ID = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
ACCOUNT = {
    "client_email": "sheet-writer@example.iam.gserviceaccount.com",
    "private_key": KEY.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode(),
}


class FakeGoogle:
    """The few Sheets calls that are used, with Google's grid limits."""

    def __init__(self) -> None:
        self.tabs: dict[str, dict[str, object]] = {
            "Sheet1": {"id": 0, "rows": 1000, "cells": [["keep me"]]}
        }
        self.calls: list[str] = []
        self.failure: httpx.Response | None = None
        self.tokens = 0
        self.transport = httpx.MockTransport(self._handle)

    def rows(self, tab: str = "Users") -> list[list[object]]:
        cells = self.tabs[tab]["cells"]
        assert isinstance(cells, list)
        return [row for row in cells if any(value != "" for value in row)]

    def _handle(self, request: httpx.Request) -> httpx.Response:
        path = unquote(request.url.path)
        self.calls.append(path.rsplit("/", 1)[-1])
        if self.failure is not None:
            return self.failure
        if request.url.host == "oauth2.googleapis.com":
            assertion = parse_qs(request.content.decode())["assertion"][0]
            claims = jwt.decode(
                assertion, KEY.public_key(), algorithms=["RS256"], audience=str(request.url)
            )
            assert claims["iss"] == ACCOUNT["client_email"]
            assert claims["scope"].endswith("/auth/spreadsheets")
            self.tokens += 1
            return httpx.Response(200, json={"access_token": "t", "expires_in": 3600})
        assert request.headers["authorization"] == "Bearer t"
        assert path.startswith(f"/v4/spreadsheets/{SHEET_ID}")
        if request.method == "GET":
            sheets = [
                {
                    "properties": {
                        "sheetId": tab["id"],
                        "title": title,
                        "gridProperties": {"rowCount": tab["rows"]},
                    }
                }
                for title, tab in self.tabs.items()
            ]
            return httpx.Response(200, json={"sheets": sheets})
        body = json.loads(request.content)
        if path.endswith("/values:batchUpdate"):
            assert body["valueInputOption"] == "RAW"
            for block in body["data"]:
                tab, start, _ = self._locate(block["range"])
                end = start + len(block["values"]) - 1
                if end > tab["rows"]:  # type: ignore[operator]
                    return httpx.Response(400, json={"error": "exceeds grid limits"})
                cells = tab["cells"]
                assert isinstance(cells, list)
                cells.extend([] for _ in range(end - len(cells)))
                cells[start - 1 : end] = block["values"]
            return httpx.Response(200, json={})
        if path.endswith(":clear"):
            tab, start, last = self._locate(path.split("/values/")[1].removesuffix(":clear"))
            assert last == chr(ord("A") + len(HEADER) - 1)
            if start > tab["rows"]:  # type: ignore[operator]
                return httpx.Response(400, json={"error": "exceeds grid limits"})
            del tab["cells"][start - 1 :]  # type: ignore[attr-defined]
            return httpx.Response(200, json={})
        for change in body["requests"]:
            if "addSheet" in change:
                new = change["addSheet"]["properties"]
                self.tabs[new["title"]] = {
                    "id": len(self.tabs),
                    "rows": new["gridProperties"]["rowCount"],
                    "cells": [],
                }
            else:
                new = change["updateSheetProperties"]["properties"]
                for tab in self.tabs.values():
                    if tab["id"] == new["sheetId"]:
                        tab["rows"] = new["gridProperties"]["rowCount"]
        return httpx.Response(200, json={})

    def _locate(self, cells: str) -> tuple[dict[str, object], int, str]:
        match = re.fullmatch(r"'(.+)'!A(\d+)(?::([A-Z]))?", cells)
        assert match, cells
        return self.tabs[match[1].replace("''", "'")], int(match[2]), match[3] or ""


@pytest.fixture
def google() -> FakeGoogle:
    return FakeGoogle()


@pytest.fixture
def sheet(google: FakeGoogle) -> Iterator[GoogleSheet]:
    sheet = GoogleSheet(SHEET_ID, "Users", ACCOUNT, transport=google.transport)
    yield sheet
    sheet.close()


def _row(number: int, name: str = "Name") -> Row:
    return [number, name, f"u{number}@example.com", "Active", "", "", 0, 0, "No"]


def test_replace_creates_the_tab_and_leaves_others_alone(
    google: FakeGoogle, sheet: GoogleSheet
) -> None:
    sheet.replace([_row(1), _row(2)])
    assert google.rows() == [[*HEADER], _row(1), _row(2)]
    assert google.rows("Sheet1") == [["keep me"]]


def test_removed_accounts_leave_no_row_behind(google: FakeGoogle, sheet: GoogleSheet) -> None:
    sheet.replace([_row(1), _row(2), _row(3)])
    sheet.replace([_row(1), _row(3)])
    assert google.rows() == [[*HEADER], _row(1), _row(3)]
    sheet.replace([])
    assert google.rows() == [[*HEADER]]


def test_long_lists_grow_the_tab(google: FakeGoogle, sheet: GoogleSheet) -> None:
    sheet.replace([_row(1)])
    rows = [_row(number) for number in range(1, 12_001)]
    sheet.replace(rows)
    assert google.rows()[1:] == rows


def test_one_token_serves_many_writes(google: FakeGoogle, sheet: GoogleSheet) -> None:
    for number in range(3):
        sheet.replace([_row(number)])
    assert google.tokens == 1


@pytest.mark.parametrize(
    ("status", "words"),
    [
        (403, "share the sheet, as Editor, with sheet-writer@"),
        (404, "was not found"),
        (429, "busy"),
        (500, "busy"),
        (400, "HTTP 400"),
    ],
)
def test_problems_are_explained(
    google: FakeGoogle, sheet: GoogleSheet, status: int, words: str
) -> None:
    sheet.replace([])
    google.failure = httpx.Response(status, json={"error": "secret detail"})
    with pytest.raises(SheetError) as error:
        sheet.replace([_row(1)])
    assert words in str(error.value)
    assert "secret detail" not in str(error.value)


def test_sync_writes_only_changes_and_recovers(google: FakeGoogle, sheet: GoogleSheet) -> None:
    rows = [_row(1)]
    sync = UserSheetSync(sheet, lambda: rows, interval=60)
    assert sync.sync() is True
    calls = len(google.calls)
    assert sync.sync() is False
    assert len(google.calls) == calls

    rows.append(_row(2))
    google.failure = httpx.Response(429, headers={"Retry-After": "300"})
    assert sync.step() == 300
    google.failure = httpx.Response(500)
    assert sync.step() == 240
    google.failure = None
    assert sync.step() == 60
    assert google.rows()[1:] == rows


def test_rows_hold_the_facts_and_no_secrets(settings: Settings) -> None:
    database = Database(settings.database_url)
    database.create_all()
    with database.session() as session:
        first = User(username="a", email="a@example.com", display_name="=1+1", password_hash="HASH")
        session.add_all([first, User(username="b", email="b@example.com", password_hash="HASH")])
        session.flush()
        for number in range(2):
            session.add(
                Project(
                    owner_id=first.id, name="p", source_type="upload", repository_path=str(number)
                )
            )
        for number in range(3):
            session.add(Scan(id=str(number), owner_id=first.id, target="t", target_name="t"))
    rows = user_rows(database)
    database.dispose()
    assert [row[1:4] + row[6:] for row in rows] == [
        ["=1+1", "a@example.com", "Active", 2, 3, "No"],
        ["", "b@example.com", "Active", 0, 0, "No"],
    ]
    assert "HASH" not in json.dumps(rows)


def test_accounts_reach_the_sheet_and_leave_it(
    make_settings: Callable[..., Settings], google: FakeGoogle, monkeypatch: pytest.MonkeyPatch
) -> None:
    created: list[UserSheetSync] = []

    class Tracked(UserSheetSync):
        def __init__(self, *args: object) -> None:
            super().__init__(*args)  # type: ignore[arg-type]
            created.append(self)

        def start(self) -> None:
            self._thread.start = lambda: None  # type: ignore[method-assign]

        def shutdown(self) -> None:
            self._sheet.close()

    monkeypatch.setattr("app.main.UserSheetSync", Tracked)
    monkeypatch.setattr(
        "app.main.open_sheet",
        lambda settings: user_sheet.open_sheet(settings, transport=google.transport),
    )
    settings = make_settings(google_sheet_id=SHEET_ID, google_service_account=json.dumps(ACCOUNT))
    with TestClient(create_app(settings)) as client:
        options = client.get("/api/v1/auth/options").json()
        assert options["accounts_in_google_sheet"] is True
        sign_up(client, "new@example.com", "New Person")
        created[0].sync()
        assert [row[1:4] for row in google.rows()[1:]] == [
            ["New Person", "new@example.com", "Active"]
        ]
        response = client.request(
            "DELETE", "/api/v1/auth/me", json={"password": PASSWORD}, headers={"Origin": ORIGIN}
        )
        assert response.status_code == 204
        created[0].sync()
        assert google.rows() == [[*HEADER]]


def test_sign_up_works_while_google_is_down(
    make_settings: Callable[..., Settings], google: FakeGoogle, monkeypatch: pytest.MonkeyPatch
) -> None:
    google.failure = httpx.Response(503)
    monkeypatch.setattr(
        "app.main.open_sheet",
        lambda settings: user_sheet.open_sheet(settings, transport=google.transport),
    )
    settings = make_settings(google_sheet_id=SHEET_ID, google_service_account=json.dumps(ACCOUNT))
    with TestClient(create_app(settings)) as client:
        assert sign_up(client) > 0


def test_sheet_is_off_by_default(client: TestClient) -> None:
    assert client.get("/api/v1/auth/options").json()["accounts_in_google_sheet"] is False


def test_settings_accept_a_link_and_need_both_values(
    make_settings: Callable[..., Settings],
) -> None:
    link = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit#gid=0"
    assert make_settings(google_sheet_id=link, google_service_account="k").google_sheet_id == (
        SHEET_ID
    )
    assert make_settings(google_sheet_id="", google_service_account="").google_sheet_id is None
    with pytest.raises(ValueError, match="set both"):
        make_settings(google_sheet_id=SHEET_ID)
    for bad in ("https://example.com/x", "short"):
        with pytest.raises(ValueError, match="ID or the link"):
            make_settings(google_sheet_id=bad, google_service_account="k")


def test_key_can_be_text_or_a_file(tmp_path: Path) -> None:
    file = tmp_path / "key.json"
    file.write_text(json.dumps({**ACCOUNT, "type": "service_account"}))
    assert load_service_account(str(file)) == load_service_account(json.dumps(ACCOUNT)) == ACCOUNT
    for bad in ("{}", "{broken", str(tmp_path / "missing.json")):
        with pytest.raises(SheetError):
            load_service_account(bad)


def test_operator_command(
    settings: Settings,
    make_settings: Callable[..., Settings],
    google: FakeGoogle,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(manage, "Settings", lambda: settings)
    assert manage.main(["sync-sheet"]) == 1
    assert "No Google Sheet is set" in capsys.readouterr().err

    ready = make_settings(google_sheet_id=SHEET_ID, google_service_account=json.dumps(ACCOUNT))
    database = Database(ready.database_url)
    database.create_all()
    with database.session() as session:
        joined = utcnow() - timedelta(days=1)
        session.add(User(username="a", email="a@example.com", password_hash="x", created_at=joined))
    database.dispose()
    monkeypatch.setattr(manage, "Settings", lambda: ready)
    monkeypatch.setattr(
        manage,
        "open_sheet",
        lambda settings: user_sheet.open_sheet(settings, transport=google.transport),
    )
    assert manage.main(["sync-sheet"]) == 0
    assert "Accounts written to the sheet: 1" in capsys.readouterr().out
    assert google.rows()[1][2] == "a@example.com"
