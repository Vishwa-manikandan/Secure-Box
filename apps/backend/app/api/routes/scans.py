"""Scan routes: create, cancel, history, detail and SARIF export."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import RunnerDep, SessionDep, SettingsDep, UserDep
from app.db.models import Scan
from app.schemas import (
    DismissRequest,
    FindingPage,
    ScanComparisonOut,
    ScanDetail,
    ScanHistory,
    ScanReport,
    ScanRequest,
    ScanSummary,
)
from app.services.comparisons import ComparisonService
from app.services.dismissals import DismissalService
from app.services.reports import render_report
from app.services.scans import ScanService

FindingFilter = Literal["all", "urgent", "critical", "high", "medium", "low", "info", "ignored"]

router = APIRouter(prefix="/scans", tags=["scans"])


async def _service(
    session: SessionDep, settings: SettingsDep, runner: RunnerDep, user: UserDep
) -> ScanService:
    return ScanService(session, settings, runner, owner_id=user.id)


ServiceDep = Annotated[ScanService, Depends(_service)]


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=None,
    responses={
        201: {"model": ScanDetail, "description": "Scan completed before the response"},
        202: {"model": ScanSummary, "description": "Scan queued for background analysis"},
        400: {"description": "Invalid or disallowed scan target"},
        409: {"description": "A scan for this target is already queued or running"},
    },
)
def create_scan(
    payload: ScanRequest,
    service: ServiceDep,
    response: Response,
    wait: bool = Query(
        default=False,
        description="Run the scan before responding and return it with findings.",
    ),
) -> ScanSummary | ScanDetail:
    scan = service.create(
        payload.target,
        payload.label,
        wait=wait,
        commit_sha=payload.commit_sha,
        branch=payload.branch,
    )
    if wait:
        response.status_code = status.HTTP_201_CREATED
        return ScanDetail.model_validate(scan)
    return ScanSummary.model_validate(scan)


@router.post(
    "/{scan_id}/cancel",
    response_model=ScanSummary,
    responses={
        404: {"description": "Scan not found"},
        409: {"description": "Scan already finished"},
    },
)
def cancel_scan(scan_id: str, service: ServiceDep) -> ScanSummary:
    scan = service.cancel(scan_id)
    return ScanSummary.model_validate(scan)


@router.get("", response_model=ScanHistory)
def list_scans(
    service: ServiceDep,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    project_id: int | None = Query(default=None),
) -> ScanHistory:
    rows, total = service.history(limit=limit, offset=offset, project_id=project_id)
    return ScanHistory(
        items=[ScanSummary.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{scan_id}/compare",
    response_model=ScanComparisonOut,
    responses={
        404: {"description": "Scan not found"},
        409: {"description": "No baseline, or the scans cannot be compared"},
    },
)
def compare_scan(
    scan_id: str,
    session: SessionDep,
    user: UserDep,
    base_scan_id: str | None = Query(
        default=None, description="Baseline scan. Defaults to the previous scan of this project."
    ),
) -> dict[str, object]:
    payload = ComparisonService(session, owner_id=user.id).compare(scan_id, base_scan_id)
    return payload


@router.get("/{scan_id}/summary", response_model=ScanReport)
def get_scan_summary(scan_id: str, service: ServiceDep) -> Scan:
    return service.get(scan_id)


@router.get("/{scan_id}/findings", response_model=FindingPage)
def list_findings(
    scan_id: str,
    service: ServiceDep,
    severity: FindingFilter = "all",
    q: str = Query(default="", max_length=200),
    fingerprint: str | None = Query(default=None, max_length=32),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> FindingPage:
    rows, total = service.findings(
        scan_id, severity=severity, query=q, fingerprint=fingerprint, limit=limit, offset=offset
    )
    return FindingPage.model_validate({"items": rows, "total": total}, from_attributes=True)


@router.post("/{scan_id}/findings/{fingerprint}/dismiss", response_model=ScanSummary)
def dismiss_finding(
    scan_id: str,
    fingerprint: str,
    payload: DismissRequest,
    session: SessionDep,
    service: ServiceDep,
) -> Scan:
    """Mark a finding as no problem, in this and every later scan of the project."""
    return DismissalService(session, service).dismiss(scan_id, fingerprint, payload.reason)


@router.delete("/{scan_id}/findings/{fingerprint}/dismiss", response_model=ScanSummary)
def restore_finding(
    scan_id: str, fingerprint: str, session: SessionDep, service: ServiceDep
) -> Scan:
    return DismissalService(session, service).restore(scan_id, fingerprint)


@router.get("/{scan_id}", response_model=ScanDetail)
def get_scan(scan_id: str, service: ServiceDep) -> Scan:
    return service.get(scan_id)


@router.get(
    "/{scan_id}/sarif",
    response_class=Response,
    responses={200: {"content": {"application/sarif+json": {}}}},
)
def export_sarif(scan_id: str, service: ServiceDep) -> Response:
    scan = service.get(scan_id)
    body, media_type, filename = render_report(scan, "sarif")
    return Response(
        content=body,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
