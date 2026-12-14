"""Project routes: GitHub import, synchronization and listing."""

from __future__ import annotations

from fastapi import APIRouter, Query, status
from sqlalchemy import func, select

from app.api.deps import GitHubClientDep, RunnerDep, SessionDep, SettingsDep
from app.core.errors import ProjectNotFoundError
from app.db.models import Project, Scan
from app.schemas import (
    ProjectImportRequest,
    ProjectImportResult,
    ProjectList,
    ProjectOut,
    ProjectSyncRequest,
    RepositorySnapshotOut,
    ScanSummary,
)
from app.services.github_import import GitHubImportService
from app.services.scans import ScanService

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=ProjectList)
def list_projects(
    session: SessionDep,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> ProjectList:
    total = session.scalar(select(func.count()).select_from(Project)) or 0
    rows = session.scalars(
        select(Project)
        .order_by(Project.updated_at.desc(), Project.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return ProjectList(items=[ProjectOut.model_validate(row) for row in rows], total=int(total))


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, session: SessionDep) -> Project:
    project = session.get(Project, project_id)
    if project is None:
        raise ProjectNotFoundError(f"Project {project_id} was not found.")
    return project


@router.post(
    "/import",
    status_code=status.HTTP_201_CREATED,
    response_model=ProjectImportResult,
    responses={
        400: {"description": "Invalid repository, archive or projects directory"},
        404: {"description": "GitHub repository or branch not found"},
        409: {"description": "A scan of this project is queued or running"},
        503: {"description": "GitHub import is disabled"},
    },
)
def import_repository(
    payload: ProjectImportRequest,
    session: SessionDep,
    settings: SettingsDep,
    runner: RunnerDep,
    client: GitHubClientDep,
) -> ProjectImportResult:
    service = GitHubImportService(
        session,
        settings,
        client=client,
        scan_service=ScanService(session, settings, runner),
    )
    project, snapshot, scan = service.import_repository(
        payload.repository,
        ref=payload.ref,
        name=payload.name,
        scan=payload.scan,
    )
    return _result(project, snapshot.as_dict(), scan)


@router.post(
    "/{project_id}/sync",
    response_model=ProjectImportResult,
    responses={
        400: {"description": "Project cannot be synchronized"},
        404: {"description": "Project or GitHub repository not found"},
        409: {"description": "A scan of this project is queued or running"},
        503: {"description": "GitHub import is disabled"},
    },
)
def sync_project(
    project_id: int,
    payload: ProjectSyncRequest,
    session: SessionDep,
    settings: SettingsDep,
    runner: RunnerDep,
    client: GitHubClientDep,
) -> ProjectImportResult:
    service = GitHubImportService(
        session,
        settings,
        client=client,
        scan_service=ScanService(session, settings, runner),
    )
    project, snapshot, scan = service.sync(project_id, ref=payload.ref, scan=payload.scan)
    return _result(project, snapshot.as_dict(), scan)


def _result(
    project: Project, snapshot: dict[str, object], scan: Scan | None
) -> ProjectImportResult:
    return ProjectImportResult(
        project=ProjectOut.model_validate(project),
        repository=RepositorySnapshotOut.model_validate(snapshot),
        scan=ScanSummary.model_validate(scan) if scan is not None else None,
    )
