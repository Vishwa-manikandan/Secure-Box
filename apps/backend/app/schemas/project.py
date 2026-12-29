"""Project (repository import) API schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.scan import ScanSummary


class ProjectImportRequest(BaseModel):
    repository: str = Field(
        min_length=1,
        max_length=512,
        description="GitHub repository as owner/name or a full GitHub URL.",
    )
    ref: str | None = Field(default=None, max_length=255, description="Branch, tag or commit.")
    name: str | None = Field(default=None, max_length=255)
    scan: bool = Field(default=True, description="Start a scan after the import or sync.")


class ProjectSyncRequest(BaseModel):
    ref: str | None = Field(default=None, max_length=255)
    scan: bool = Field(default=True)


class RepositorySnapshotOut(BaseModel):
    owner: str
    name: str
    full_name: str
    ref: str
    commit_sha: str
    files: int
    bytes: int


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    source_type: str
    repository_name: str | None
    default_branch: str | None
    external_id: str | None
    last_commit_sha: str | None = None
    last_synced_at: datetime | None = None
    last_sync_error: str | None = None
    created_at: datetime
    updated_at: datetime


class ProjectList(BaseModel):
    items: list[ProjectOut]
    total: int


class ProjectImportResult(BaseModel):
    project: ProjectOut
    repository: RepositorySnapshotOut
    scan: ScanSummary | None = None


class ProjectUploadResult(BaseModel):
    project: ProjectOut
    scan: ScanSummary
