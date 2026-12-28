"""Remediation API schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import Remediation
from app.remediation.planner import RULES_BY_ID

RemediationStatus = Literal["proposed", "approved", "applied", "verified", "rolled_back", "failed"]


class RemediationRequest(BaseModel):
    scan_id: str = Field(min_length=1, max_length=36)
    fingerprint: str = Field(min_length=1, max_length=32)


class RemediationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    scan_id: str
    title: str | None = None
    severity: str | None = None
    project_name: str = ""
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
    verification: dict[str, Any]
    error: str | None
    created_at: datetime
    updated_at: datetime
    approved_at: datetime | None
    applied_at: datetime | None
    verified_at: datetime | None
    rolled_back_at: datetime | None

    @classmethod
    def from_record(cls, record: Remediation) -> RemediationOut:
        rule = RULES_BY_ID.get(record.rule_id)
        out = cls.model_validate(record)
        out.title = record.title or (rule.title if rule else record.rule_id)
        out.severity = record.severity or (rule.severity.value if rule else "info")
        out.project_name = record.scan.display_target
        return out


class RemediationList(BaseModel):
    items: list[RemediationOut]
    total: int
    limit: int
    offset: int
