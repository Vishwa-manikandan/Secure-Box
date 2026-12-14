"""Remediation API schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

RemediationStatus = Literal["proposed", "approved", "applied", "verified", "rolled_back", "failed"]


class RemediationRequest(BaseModel):
    scan_id: str = Field(min_length=1, max_length=36)
    fingerprint: str = Field(min_length=1, max_length=32)


class RemediationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    scan_id: str
    finding_id: int | None
    fingerprint: str
    rule_id: str
    path: str
    status: RemediationStatus
    explanation: str
    impact: str
    patch: str | None
    manual_steps: list[str]
    generated_by: str
    workspace_path: str | None
    verification: dict[str, Any]
    error: str | None
    created_at: datetime
    updated_at: datetime
    approved_at: datetime | None
    applied_at: datetime | None
    verified_at: datetime | None
    rolled_back_at: datetime | None


class RemediationList(BaseModel):
    items: list[RemediationOut]
    total: int
    limit: int
    offset: int
