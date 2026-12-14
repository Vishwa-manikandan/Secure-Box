"""FastAPI dependencies."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated, cast

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.session import Database
from app.services.github_import import GitHubClient
from app.services.scan_runner import ScanRunner


def get_app_settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def get_database(request: Request) -> Database:
    return cast(Database, request.app.state.db)


def get_session(db: Annotated[Database, Depends(get_database)]) -> Iterator[Session]:
    with db.session() as session:
        yield session


def get_scan_runner(request: Request) -> ScanRunner:
    return cast(ScanRunner, request.app.state.scan_runner)


def get_github_client(request: Request, settings: SettingsDep) -> GitHubClient:
    injected = getattr(request.app.state, "github_client", None)
    if injected is not None:
        return cast(GitHubClient, injected)
    return GitHubClient(settings)


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
SessionDep = Annotated[Session, Depends(get_session)]
RunnerDep = Annotated[ScanRunner, Depends(get_scan_runner)]
GitHubClientDep = Annotated[GitHubClient, Depends(get_github_client)]
