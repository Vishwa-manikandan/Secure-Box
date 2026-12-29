"""Remediation routes: propose, approve, apply, roll back."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import RunnerDep, SessionDep, SettingsDep, UserDep
from app.schemas.remediation import (
    RemediationList,
    RemediationOut,
    RemediationRequest,
)
from app.services.remediations import RemediationService

router = APIRouter(prefix="/remediations", tags=["remediations"])


async def _service(
    session: SessionDep, settings: SettingsDep, runner: RunnerDep, user: UserDep
) -> RemediationService:
    return RemediationService(
        session, settings, owner_id=user.id, vulnerabilities=runner.vulnerabilities
    )


ServiceDep = Annotated[RemediationService, Depends(_service)]


@router.post(
    "",
    response_model=RemediationOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"description": "Scan or finding not found"},
        409: {"description": "A remediation already exists for this finding"},
    },
)
def propose_remediation(payload: RemediationRequest, service: ServiceDep) -> RemediationOut:
    record = service.propose(payload.scan_id, payload.fingerprint)
    return RemediationOut.from_record(record)


@router.get("", response_model=RemediationList)
def list_remediations(
    service: ServiceDep,
    scan_id: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> RemediationList:
    rows, total = service.history(limit=limit, offset=offset, scan_id=scan_id)
    return RemediationList(
        items=[RemediationOut.from_record(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{remediation_id}", response_model=RemediationOut)
def get_remediation(remediation_id: str, service: ServiceDep) -> RemediationOut:
    return RemediationOut.from_record(service.get(remediation_id))


@router.post(
    "/{remediation_id}/approve",
    response_model=RemediationOut,
    responses={409: {"description": "Invalid state or no automatic patch"}},
)
def approve_remediation(remediation_id: str, service: ServiceDep) -> RemediationOut:
    return RemediationOut.from_record(service.approve(remediation_id))


@router.post(
    "/{remediation_id}/apply",
    response_model=RemediationOut,
    responses={409: {"description": "Not approved or already applied"}},
)
def apply_remediation(remediation_id: str, service: ServiceDep) -> RemediationOut:
    return RemediationOut.from_record(service.apply(remediation_id))


@router.post(
    "/{remediation_id}/rollback",
    response_model=RemediationOut,
    responses={409: {"description": "Nothing to roll back"}},
)
def rollback_remediation(remediation_id: str, service: ServiceDep) -> RemediationOut:
    return RemediationOut.from_record(service.rollback(remediation_id))
