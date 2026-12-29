"""FastAPI application factory."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.errors import AppError, error_body
from app.core.logging import configure_logging
from app.db.session import Database
from app.scanners.dependencies import OsvClient, VulnerabilityLookup
from app.services.accounts import LoginThrottle
from app.services.mailer import Mailer, open_mailer
from app.services.scan_runner import ScanRunner
from app.services.user_sheet import UserSheetSync, open_sheet, user_rows

logger = logging.getLogger("securebox.api")


def create_app(
    settings: Settings | None = None,
    *,
    vulnerabilities: VulnerabilityLookup | None = None,
    mailer: Mailer | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        sheet = open_sheet(settings)
        database = Database(settings.database_url)
        if settings.environment == "test":
            database.create_all()
        else:
            database.require_current_schema()
        app.state.db = database
        osv = None
        if vulnerabilities is None and settings.package_check_enabled:
            osv = OsvClient(settings.osv_api_base)
        runner = ScanRunner(database, settings, vulnerabilities=vulnerabilities or osv)
        runner.recover_interrupted()
        app.state.scan_runner = runner
        app.state.mailer = mailer or open_mailer(settings)
        app.state.login_throttle = LoginThrottle(
            settings.login_max_failures, settings.login_window_seconds
        )
        sheet_sync = (
            UserSheetSync(
                sheet, lambda: user_rows(database), settings.google_sheet_interval_seconds
            )
            if sheet is not None
            else None
        )
        if sheet_sync is not None:
            sheet_sync.start()
        logger.info(
            "api.startup",
            extra={"context": {"environment": settings.environment, "prefix": settings.api_prefix}},
        )
        try:
            yield
        finally:
            if sheet_sync is not None:
                sheet_sync.shutdown()
            runner.shutdown()
            if osv is not None:
                osv.close()
            if app.state.mailer is not None:
                app.state.mailer.close()
            database.dispose()

    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        description="Repository security scanning with explicit coverage accounting.",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url=None,
        openapi_url="/openapi.json",
    )
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next: Any) -> Any:
        incoming = request.headers.get("X-Request-ID", "")
        request_id = incoming if incoming.isalnum() and len(incoming) <= 64 else uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith(settings.api_prefix):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_body(
                exc.code,
                exc.message,
                request_id=getattr(request.state, "request_id", None),
                details=exc.details,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {
                "loc": list(error.get("loc", [])),
                "msg": str(error.get("msg", "")).removeprefix("Value error, "),
                "type": error.get("type", ""),
            }
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=error_body(
                "validation_error",
                "Request failed validation.",
                request_id=getattr(request.state, "request_id", None),
                details=details,
            ),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.exception("api.unhandled", extra={"context": {"request_id": request_id}})
        return JSONResponse(
            status_code=500,
            content=error_body(
                "internal_error",
                "An unexpected error occurred.",
                request_id=request_id,
            ),
        )

    @app.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        return {
            "service": "securebox-api",
            "docs": "/docs",
            "health": f"{settings.api_prefix}/health",
        }

    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
