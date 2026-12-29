"""FastAPI dependencies."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated, cast

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.auth import session_is_active
from app.core.config import Settings
from app.core.errors import AuthenticationRequiredError
from app.core.security import (
    COOKIE_ACCESS,
    COOKIE_CSRF,
    CSRF_HEADER,
    decode_access_token,
    validate_csrf,
    validate_origin,
)
from app.db.models import AuthSession, User
from app.db.session import Database
from app.services.github_import import GitHubClient, stored_github_token
from app.services.scan_runner import ScanRunner

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

# FastAPI sends every plain function to another thread. The ones that only look
# something up are "async", so they run in place and cost nothing.


async def get_app_settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


async def get_database(request: Request) -> Database:
    return cast(Database, request.app.state.db)


def get_session(db: Annotated[Database, Depends(get_database)]) -> Iterator[Session]:
    with db.session() as session:
        yield session


async def get_scan_runner(request: Request) -> ScanRunner:
    return cast(ScanRunner, request.app.state.scan_runner)


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
SessionDep = Annotated[Session, Depends(get_session)]
RunnerDep = Annotated[ScanRunner, Depends(get_scan_runner)]


@dataclass(frozen=True)
class Principal:
    user: User
    session_id: str


async def require_same_origin(request: Request, settings: SettingsDep) -> None:
    """Guard for endpoints that run before a session exists."""
    validate_origin(
        request.headers.get("origin"),
        settings,
        sec_fetch_site=request.headers.get("sec-fetch-site"),
    )


def require_csrf(request: Request, settings: SettingsDep) -> None:
    validate_csrf(
        request.cookies.get(COOKIE_CSRF, ""),
        request.headers.get(CSRF_HEADER, ""),
        request.headers.get("origin"),
        settings,
        sec_fetch_site=request.headers.get("sec-fetch-site"),
    )


def get_principal(request: Request, session: SessionDep, settings: SettingsDep) -> Principal:
    token = request.cookies.get(COOKIE_ACCESS)
    if not token:
        raise AuthenticationRequiredError("Sign in to continue.")
    claims = decode_access_token(token, settings)
    auth_session = session.get(AuthSession, claims.session_id)
    if (
        auth_session is None
        or auth_session.user_id != claims.user_id
        or not session_is_active(auth_session)
    ):
        raise AuthenticationRequiredError("Your session has ended. Sign in again.")
    user = session.get(User, claims.user_id)
    if user is None or not user.is_active:
        raise AuthenticationRequiredError("Sign in to continue.")
    if request.method not in SAFE_METHODS:
        require_csrf(request, settings)
    return Principal(user=user, session_id=auth_session.id)


PrincipalDep = Annotated[Principal, Depends(get_principal)]


async def get_current_user(principal: PrincipalDep) -> User:
    return principal.user


UserDep = Annotated[User, Depends(get_current_user)]


def get_github_client(
    request: Request, settings: SettingsDep, session: SessionDep, user: UserDep
) -> Iterator[GitHubClient]:
    injected = getattr(request.app.state, "github_client", None)
    if injected is not None:
        yield cast(GitHubClient, injected)
        return
    with GitHubClient(settings, user_token=stored_github_token(session, user, settings)) as client:
        yield client


GitHubClientDep = Annotated[GitHubClient, Depends(get_github_client)]
