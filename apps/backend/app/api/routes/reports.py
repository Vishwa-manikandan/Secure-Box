"""Report routes: generate real reports from persisted scan records."""

from __future__ import annotations

from fastapi import APIRouter, Query, Response

from app.api.deps import SessionDep, SettingsDep, UserDep
from app.core.errors import UnsupportedReportFormatError
from app.services.comparisons import ComparisonService
from app.services.reports import SUPPORTED_FORMATS, render_report
from app.services.scans import ScanService

router = APIRouter(prefix="/scans", tags=["reports"])

_ALLOWED = {"json", "markdown", "sarif", "md"}


@router.get(
    "/{scan_id}/report",
    response_class=Response,
    responses={
        200: {"description": "Generated report (JSON, Markdown, or SARIF)"},
        400: {"description": "Unsupported format"},
        404: {"description": "Scan not found"},
    },
)
def get_scan_report(
    scan_id: str,
    session: SessionDep,
    settings: SettingsDep,
    user: UserDep,
    format: str = Query(default="json", description="Report format: json, markdown, or sarif"),
    base_scan_id: str | None = Query(
        default=None,
        description="Optional baseline scan. Adds a change summary to the report.",
    ),
) -> Response:
    normalized = (format or "").lower().strip()
    if normalized not in _ALLOWED:
        raise UnsupportedReportFormatError(
            f"Unsupported report format '{format}'. Supported formats: json, markdown, sarif.",
            details={"supported": sorted(SUPPORTED_FORMATS)},
        )
    scan = ScanService(session, settings, owner_id=user.id).get(scan_id)
    comparison = None
    if base_scan_id:
        comparison = ComparisonService(session, owner_id=user.id).compare(
            scan_id, base_scan_id, persist=False
        )
    body, media_type, filename = render_report(scan, normalized, comparison)
    return Response(
        content=body,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
