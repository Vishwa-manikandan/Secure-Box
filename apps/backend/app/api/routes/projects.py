"""Project routes: GitHub import, ZIP upload, synchronization and deletion."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Annotated

from anyio import to_thread
from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.api.deps import GitHubClientDep, RunnerDep, SessionDep, SettingsDep, UserDep
from app.core.errors import UploadError
from app.db.models import Project, Scan
from app.schemas import (
    ProjectImportRequest,
    ProjectImportResult,
    ProjectList,
    ProjectOut,
    ProjectSyncRequest,
    ProjectUploadResult,
    RepositorySnapshotOut,
    ScanSummary,
)
from app.services.github_import import GitHubImportService
from app.services.projects import ProjectService
from app.services.scans import ScanService

router = APIRouter(prefix="/projects", tags=["projects"])


async def _projects(
    session: SessionDep, settings: SettingsDep, runner: RunnerDep, user: UserDep
) -> ProjectService:
    return ProjectService(
        session,
        settings,
        owner_id=user.id,
        scan_service=ScanService(session, settings, runner, owner_id=user.id),
    )


async def _github(
    session: SessionDep,
    settings: SettingsDep,
    runner: RunnerDep,
    user: UserDep,
    client: GitHubClientDep,
) -> GitHubImportService:
    return GitHubImportService(
        session,
        settings,
        owner_id=user.id,
        client=client,
        scan_service=ScanService(session, settings, runner, owner_id=user.id),
    )


ProjectsDep = Annotated[ProjectService, Depends(_projects)]
GitHubDep = Annotated[GitHubImportService, Depends(_github)]


@router.get("", response_model=ProjectList)
def list_projects(
    service: ProjectsDep,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    q: str = Query(default="", max_length=200),
) -> ProjectList:
    rows, total = service.list(limit=limit, offset=offset, query=q)
    return ProjectList(items=[ProjectOut.model_validate(row) for row in rows], total=total)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, service: ProjectsDep) -> Project:
    return service.get(project_id)


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={409: {"description": "A scan of this project is queued or running"}},
)
def delete_project(project_id: int, service: ProjectsDep) -> Response:
    """Delete the project, its stored code, scans and fixes."""
    service.delete(project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{project_id}/scan",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=ScanSummary,
    responses={409: {"description": "A scan of this project is queued or running"}},
)
def scan_project(project_id: int, service: ProjectsDep) -> ScanSummary:
    return ScanSummary.model_validate(service.scan(service.get(project_id)))


@router.post(
    "/upload",
    status_code=status.HTTP_201_CREATED,
    response_model=ProjectUploadResult,
    openapi_extra={"requestBody": {"content": {"application/zip": {}}, "required": True}},
    responses={400: {"description": "Invalid, unsafe or oversized ZIP archive"}},
)
async def upload_project(
    request: Request,
    service: ProjectsDep,
    settings: SettingsDep,
    name: str = Query(default="", max_length=255),
    project_id: int | None = Query(
        default=None, description="Upload a new version of this project."
    ),
) -> ProjectUploadResult:
    """Store the ZIP in the request body as a project and scan it."""
    with tempfile.TemporaryDirectory(prefix="securebox-upload-") as folder:
        archive = Path(folder) / "upload.zip"
        size = 0
        with archive.open("wb") as handle:
            async for chunk in request.stream():
                size += len(chunk)
                if size > settings.max_upload_bytes:
                    limit = settings.max_upload_bytes // (1024 * 1024)
                    raise UploadError(f"The ZIP is larger than the {limit} MB limit.")
                handle.write(chunk)

        def store() -> ProjectUploadResult:
            project = service.upload(archive, name, project_id=project_id)
            return ProjectUploadResult(
                project=ProjectOut.model_validate(project),
                scan=ScanSummary.model_validate(service.scan(project)),
            )

        return await to_thread.run_sync(store)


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
def import_repository(payload: ProjectImportRequest, service: GitHubDep) -> ProjectImportResult:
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
    project_id: int, payload: ProjectSyncRequest, service: GitHubDep
) -> ProjectImportResult:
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
