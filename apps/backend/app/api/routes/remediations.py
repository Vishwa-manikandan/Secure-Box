"""Remediation routes: propose, approve, apply, roll back."""

from __future__ import annotations

from fastapi import APIRouter, Query, status

from app.api.deps import SessionDep, SettingsDep
from app.schemas.remediation import (
    RemediationList,
    RemediationOut,
    RemediationRequest,
)
from app.services.remediations import RemediationService

router = APIRouter(prefix="/remediations", tags=["remediations"])


@router.post(
    "",
    response_model=RemediationOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"description": "Scan or finding not found"},
        409: {"description": "A remediation already exists for this finding"},
    },
)
def propose_remediation(
    payload: RemediationRequest, session: SessionDep, settings: SettingsDep
) -> RemediationOut:
    record = RemediationService(session, settings).propose(payload.scan_id, payload.fingerprint)
    return RemediationOut.model_validate(record)


@router.get("", response_model=RemediationList)
def list_remediations(
    session: SessionDep,
    settings: SettingsDep,
    scan_id: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> RemediationList:
    rows, total = RemediationService(session, settings).history(
        limit=limit, offset=offset, scan_id=scan_id
    )
    return RemediationList(
        items=[RemediationOut.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{remediation_id}", response_model=RemediationOut)
def get_remediation(
    remediation_id: str, session: SessionDep, settings: SettingsDep
) -> RemediationOut:
    return RemediationOut.model_validate(RemediationService(session, settings).get(remediation_id))


@router.post(
    "/{remediation_id}/approve",
    response_model=RemediationOut,
    responses={409: {"description": "Invalid state or no automatic patch"}},
)
def approve_remediation(
    remediation_id: str, session: SessionDep, settings: SettingsDep
) -> RemediationOut:
    return RemediationOut.model_validate(
        RemediationService(session, settings).approve(remediation_id)
    )


@router.post(
    "/{remediation_id}/apply",
    response_model=RemediationOut,
    responses={409: {"description": "Not approved or already applied"}},
)
def apply_remediation(
    remediation_id: str, session: SessionDep, settings: SettingsDep
) -> RemediationOut:
    return RemediationOut.model_validate(
        RemediationService(session, settings).apply(remediation_id)
    )


@router.post(
    "/{remediation_id}/rollback",
    response_model=RemediationOut,
    responses={409: {"description": "Nothing to roll back"}},
)
def rollback_remediation(
    remediation_id: str, session: SessionDep, settings: SettingsDep
) -> RemediationOut:
    return RemediationOut.model_validate(
        RemediationService(session, settings).rollback(remediation_id)
    )
