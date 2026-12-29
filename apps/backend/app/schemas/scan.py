"""API schemas (Pydantic v2)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, computed_field

from app.services.scoring import security_score


class ScanRequest(BaseModel):
    target: str = Field(
        min_length=1,
        max_length=1024,
        description="File or directory to scan. Must resolve inside SECUREBOX_SCAN_ROOTS.",
    )
    label: str | None = Field(default=None, max_length=120)
    commit_sha: str | None = Field(default=None, max_length=64)
    branch: str | None = Field(default=None, max_length=255)


class FindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    rule_id: str
    title: str
    severity: Literal["critical", "high", "medium", "low", "info"]
    category: str
    path: str
    line: int
    column: int
    end_line: int | None = None
    end_column: int | None = None
    snippet: str
    fingerprint: str
    confidence: int = 80
    cwe: str | None = None
    remediation: str = ""
    details: dict[str, Any] | None = None
    dismissed: bool = False


class SkipOut(BaseModel):
    path: str
    reason: str
    size: int | None = None


class InventoryOut(BaseModel):
    path: str
    size: int
    language: str


class CoverageOut(BaseModel):
    """Coverage for a scan, including one still queued or running."""

    files_discovered: int = 0
    files_scanned: int = 0
    files_skipped: int = 0
    bytes_scanned: int = 0
    skipped: list[SkipOut] = Field(default_factory=list)
    skipped_counts: dict[str, int] = Field(default_factory=dict)
    ignored_directories: list[str] = Field(default_factory=list)
    inventory: list[InventoryOut] = Field(default_factory=list)
    files_by_language: dict[str, int] = Field(default_factory=dict)
    inventory_truncated: bool = False
    truncated: bool = False
    notes: list[str] = Field(default_factory=list)


class ScanSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: int | None = None
    label: str | None
    target: str = Field(validation_alias=AliasChoices("display_target", "target"))
    target_name: str
    status: str
    commit_sha: str | None = None
    branch: str | None = None
    created_at: datetime
    queued_at: datetime | None = None
    started_at: datetime | None = None
    cancel_requested_at: datetime | None = None
    cancelled_at: datetime | None = None
    completed_at: datetime | None
    duration_ms: int
    files_discovered: int
    files_scanned: int
    files_skipped: int
    findings_count: int
    dismissed_count: int = 0
    severity_counts: dict[str, int]
    error: str | None = None
    error_code: str | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def score(self) -> int | None:
        """A stopped or failed scan read only a part of the code, so it has none."""
        return security_score(self.severity_counts) if self.status == "completed" else None


class ScanDetail(ScanSummary):
    # Without the ignored ones, like every count.
    findings: list[FindingOut] = Field(validation_alias=AliasChoices("open_findings", "findings"))
    coverage: CoverageOut


class ScanReport(ScanSummary):
    """A scan without its findings, which can be thousands."""

    coverage: CoverageOut


class FindingRow(FindingOut):
    id: int


class DismissRequest(BaseModel):
    reason: Literal["false_positive", "accepted", "test_code"]


class FindingPage(BaseModel):
    items: list[FindingRow]
    total: int


class ScanHistory(BaseModel):
    items: list[ScanSummary]
    total: int
    limit: int
    offset: int


class ComparisonCounts(BaseModel):
    new: int
    fixed: int
    reopened: int
    unchanged: int
    net_change: int


class ScanComparisonOut(BaseModel):
    base: dict[str, Any]
    head: dict[str, Any]
    counts: ComparisonCounts
    new: list[dict[str, Any]]
    fixed: list[dict[str, Any]]
    reopened: list[dict[str, Any]]
    unchanged: list[dict[str, Any]]
    truncated: bool
    generated_at: str | None = None


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    version: str
    environment: str
    database: Literal["ok", "unavailable"]


class RuleOut(BaseModel):
    id: str
    title: str
    severity: str
    category: str
    description: str
    remediation: str
    cwe: str | None = None
    fileGlobs: list[str]
    confidence: int = 80


class RuleCatalog(BaseModel):
    total: int
    rules: list[RuleOut]


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Any | None = None
    requestId: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail
