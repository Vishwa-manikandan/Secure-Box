"""Dashboard API schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.schemas.remediation import RemediationOut
from app.schemas.scan import ScanSummary


class OverviewProject(BaseModel):
    id: int
    # Its place among the owner's projects, oldest first. The web app colours by it.
    number: int
    name: str
    source_type: str
    score: int | None
    findings_count: int | None
    severity_counts: dict[str, int]
    last_scan_id: str | None
    last_scan_at: datetime | None


class OverviewFinding(BaseModel):
    scan_id: str
    fingerprint: str
    title: str
    severity: str
    path: str
    line: int
    project_name: str
    fix_id: str | None
    fix_status: str | None


class OverviewProjectPage(BaseModel):
    items: list[OverviewProject]
    total: int


class ActivitySlot(BaseModel):
    """Scans started within one quarter of an hour.

    The browser adds them up by its own local day. Every time zone starts its
    day on a quarter of an hour.
    """

    start: datetime
    scans: int
    failed: int


class OverviewActivity(BaseModel):
    id: str
    label: str
    status: str
    created_at: datetime
    findings_count: int


class Overview(BaseModel):
    score: int | None
    score_change: int | None
    open_findings: dict[str, int]
    open_total: int
    projects_total: int
    projects: list[OverviewProject]
    pending_fixes: list[RemediationOut]
    pending_fixes_total: int
    priorities: list[OverviewFinding]
    activity: list[OverviewActivity]
    activity_slots: list[ActivitySlot]
    latest_scan: ScanSummary | None
