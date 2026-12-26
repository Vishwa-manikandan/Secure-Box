"""Keep a tab of a Google Sheet equal to the list of accounts.

The database stays the source. The whole list is written again whenever it
changed, so a failed or repeated write repairs itself, and deleting an account
also removes its row. Requests never wait for Google.
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
import jwt
from sqlalchemy import func, select

from app.core.config import Settings
from app.db.models import AuthSession, GitHubIntegration, Project, Scan, User
from app.db.session import Database

logger = logging.getLogger("securebox.user_sheet")

SCOPE = "https://www.googleapis.com/auth/spreadsheets"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SHEETS_URL = "https://sheets.googleapis.com/v4/spreadsheets"
CHUNK_ROWS = 5_000
SPARE_ROWS = 200
MAX_WAIT_SECONDS = 900.0

# Passwords, tokens, code and findings are never part of this list.
HEADER = (
    "ID",
    "Name",
    "Email",
    "Status",
    "Signed up (UTC)",
    "Last sign-in (UTC)",
    "Projects",
    "Scans",
    "GitHub connected",
)
LAST_COLUMN = chr(ord("A") + len(HEADER) - 1)

Row = list[str | int]


class SheetError(Exception):
    """A problem with the sheet, in words an operator can act on."""

    def __init__(self, message: str, *, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


def _stamp(value: datetime | None) -> str:
    if value is None:
        return ""
    aware = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    return aware.astimezone(UTC).strftime("%Y-%m-%d %H:%M")


def user_rows(database: Database) -> list[Row]:
    """One row for each account, oldest first."""

    def count(model: type[Project] | type[Scan]) -> Any:
        return (
            select(model.owner_id, func.count().label("total")).group_by(model.owner_id).subquery()
        )

    projects, scans = count(Project), count(Scan)
    sign_ins = (
        select(AuthSession.user_id, func.max(AuthSession.created_at).label("latest"))
        .group_by(AuthSession.user_id)
        .subquery()
    )
    connected = (
        select(GitHubIntegration.id)
        .where(GitHubIntegration.owner_id == User.id, GitHubIntegration.status == "active")
        .exists()
    )
    query = (
        select(
            User.id,
            User.display_name,
            User.email,
            User.is_active,
            User.created_at,
            sign_ins.c.latest,
            projects.c.total,
            scans.c.total,
            connected,
        )
        .outerjoin(projects, projects.c.owner_id == User.id)
        .outerjoin(scans, scans.c.owner_id == User.id)
        .outerjoin(sign_ins, sign_ins.c.user_id == User.id)
        .order_by(User.id)
    )
    with database.session() as session:
        accounts: Any = session.execute(query)
        return [
            [
                user_id,
                name or "",
                email or "",
                "Active" if active else "Closed",
                _stamp(created),
                _stamp(latest),
                project_total or 0,
                scan_total or 0,
                "Yes" if has_github else "No",
            ]
            for (
                user_id,
                name,
                email,
                active,
                created,
                latest,
                project_total,
                scan_total,
                has_github,
            ) in accounts
        ]


def load_service_account(value: str) -> dict[str, str]:
    """Read a service account key from JSON text or from a file path."""
    raw = value.strip()
    try:
        if not raw.startswith("{"):
            raw = Path(raw).expanduser().read_text(encoding="utf-8")
        account = json.loads(raw)
        return {key: str(account[key]) for key in ("client_email", "private_key")}
    except OSError as exc:
        raise SheetError("The Google service account key file cannot be read.") from exc
    except (KeyError, TypeError, ValueError) as exc:
        raise SheetError("The Google service account key is not a valid JSON key file.") from exc


class GoogleSheet:
    """One tab of one spreadsheet."""

    def __init__(
        self,
        spreadsheet_id: str,
        tab: str,
        account: dict[str, str],
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.tab = tab
        self._account = account
        self._url = f"{SHEETS_URL}/{quote(spreadsheet_id, safe='')}"
        self._client = httpx.Client(timeout=30.0, transport=transport)
        self._token = ""
        self._token_expires = 0.0

    def close(self) -> None:
        self._client.close()

    def replace(self, rows: list[Row]) -> None:
        """Make the tab hold exactly these rows, below a header."""
        table: list[Row] = [[*HEADER], *rows]
        self._make_room(len(table) + 1)
        data = [
            {
                "range": self._range(f"A{start + 1}"),
                "majorDimension": "ROWS",
                "values": table[start : start + CHUNK_ROWS],
            }
            for start in range(0, len(table), CHUNK_ROWS)
        ]
        for block in data:
            # RAW stores text as typed. A name such as "=IMPORTXML(…)" never runs as a formula.
            self._call("POST", "/values:batchUpdate", {"valueInputOption": "RAW", "data": [block]})
        # Rows of deleted accounts are left below the table.
        rest = self._range(f"A{len(table) + 1}:{LAST_COLUMN}")
        self._call("POST", f"/values/{quote(rest, safe='')}:clear", {})

    def _range(self, cells: str) -> str:
        name = self.tab.replace("'", "''")
        return f"'{name}'!{cells}"

    def _make_room(self, rows: int) -> None:
        """Create the tab if needed, and grow it, because Google rejects writes past its end."""
        found = self._call("GET", "?fields=sheets.properties(sheetId,title,gridProperties)")
        for sheet in found.get("sheets", []):
            properties = sheet["properties"]
            if properties["title"] != self.tab:
                continue
            if properties.get("gridProperties", {}).get("rowCount", 0) >= rows:
                return
            change: dict[str, Any] = {
                "updateSheetProperties": {
                    "properties": {
                        "sheetId": properties["sheetId"],
                        "gridProperties": {"rowCount": rows + SPARE_ROWS},
                    },
                    "fields": "gridProperties.rowCount",
                }
            }
            break
        else:
            grid = {
                "rowCount": rows + SPARE_ROWS,
                "columnCount": len(HEADER),
                "frozenRowCount": 1,
            }
            change = {"addSheet": {"properties": {"title": self.tab, "gridProperties": grid}}}
        self._call("POST", ":batchUpdate", {"requests": [change]})

    def _bearer(self) -> str:
        now = time.time()
        if now >= self._token_expires:
            claims = {
                "iss": self._account["client_email"],
                "scope": SCOPE,
                "aud": TOKEN_URL,
                "iat": int(now),
                "exp": int(now) + 3600,
            }
            try:
                assertion = jwt.encode(claims, self._account["private_key"], algorithm="RS256")
            except (jwt.PyJWTError, ValueError, TypeError) as exc:
                raise SheetError("The private key of the service account is not valid.") from exc
            body = self._send(
                "POST",
                TOKEN_URL,
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                    "assertion": assertion,
                },
            )
            self._token = str(body.get("access_token", ""))
            self._token_expires = now + float(body.get("expires_in", 3600)) - 120
        return self._token

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._send(
            method,
            self._url + path,
            json=body,
            headers={"Authorization": f"Bearer {self._bearer()}"},
        )

    def _send(self, method: str, url: str, **options: Any) -> dict[str, Any]:
        try:
            response = self._client.request(method, url, **options)
        except httpx.HTTPError as exc:
            raise SheetError("Google could not be reached.") from exc
        if response.is_success:
            try:
                result = response.json()
            except ValueError as exc:
                raise SheetError("Google sent an answer that could not be read.") from exc
            return result if isinstance(result, dict) else {}
        status = response.status_code
        if status == 429 or status >= 500:
            wait = response.headers.get("retry-after", "")
            raise SheetError(
                f"Google is busy (HTTP {status}).",
                retry_after=float(wait) if wait.isdigit() else None,
            )
        self._token_expires = 0.0
        if url == TOKEN_URL:
            raise SheetError("Google refused the service account key. Create a new key.")
        if status in {401, 403}:
            raise SheetError(
                "Google denied access. Turn on the Google Sheets API and share the sheet, as "
                f"Editor, with {self._account['client_email']}."
            )
        if status == 404:
            raise SheetError("The Google Sheet was not found. Check SECUREBOX_GOOGLE_SHEET_ID.")
        raise SheetError(f"Google rejected the update (HTTP {status}).")


def open_sheet(
    settings: Settings, *, transport: httpx.BaseTransport | None = None
) -> GoogleSheet | None:
    """The configured sheet, or None when this feature is off."""
    if settings.google_sheet_id is None or settings.google_service_account is None:
        return None
    account = load_service_account(settings.google_service_account.get_secret_value())
    return GoogleSheet(
        settings.google_sheet_id, settings.google_sheet_tab, account, transport=transport
    )


class UserSheetSync:
    """Checks for changes at a fixed pace, in one background thread."""

    def __init__(
        self,
        sheet: GoogleSheet,
        load: Callable[[], list[Row]],
        interval: float,
    ) -> None:
        self._sheet = sheet
        self._load = load
        self._interval = interval
        self._written: str | None = None
        self._failures = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="user-sheet", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def shutdown(self) -> None:
        self._stop.set()
        self._thread.join(timeout=5)
        self._sheet.close()

    def sync(self) -> bool:
        """Write the list if it changed since the last write. True when it was written."""
        rows = self._load()
        digest = hashlib.sha256(json.dumps(rows).encode("utf-8")).hexdigest()
        if digest == self._written:
            return False
        self._sheet.replace(rows)
        self._written = digest
        logger.info("user_sheet.written", extra={"context": {"rows": len(rows)}})
        return True

    def step(self) -> float:
        """Sync once and return how long to wait before the next time."""
        try:
            self.sync()
        except Exception as error:
            # The API must keep working whatever happens here.
            self._failures += 1
            known = isinstance(error, SheetError)
            logger.warning(
                "user_sheet.failed",
                extra={"context": {"reason": str(error) if known else type(error).__name__}},
            )
            asked = error.retry_after if isinstance(error, SheetError) else None
            backoff = self._interval * float(2 ** min(self._failures, 10))
            return min(max(asked or 0.0, backoff), MAX_WAIT_SECONDS)
        self._failures = 0
        return self._interval

    def _run(self) -> None:
        while not self._stop.wait(self.step()):
            pass
