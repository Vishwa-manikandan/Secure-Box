"""Health endpoint."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Request, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.db.session import Database
from app.schemas import HealthOut

router = APIRouter(tags=["meta"])


@router.get("/health", response_model=HealthOut)
def health(request: Request, response: Response) -> HealthOut:
    settings: Settings = request.app.state.settings
    database: Database = request.app.state.db
    database_status: Literal["ok", "unavailable"] = "ok"
    try:
        with database.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        database_status = "unavailable"
        response.status_code = 503

    return HealthOut(
        status="ok" if database_status == "ok" else "degraded",
        service="securebox-api",
        version=settings.version,
        environment=settings.environment,
        database=database_status,
    )
