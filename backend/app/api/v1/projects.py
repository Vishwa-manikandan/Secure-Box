from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.models.all_models import Project
from app.repositories.project import ProjectRepository
from app.schemas.project import ProjectCreate, ProjectResponse, ProjectUpdate

router = APIRouter(prefix="/projects", tags=["projects"])


async def get_repository(db: Annotated[AsyncSession, Depends(get_db)]) -> ProjectRepository:
    return ProjectRepository(db)


Projects = Annotated[ProjectRepository, Depends(get_repository)]


async def existing_project(project_id: int, projects: Projects) -> Project:
    project = await projects.get(project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    return project


ExistingProject = Annotated[Project, Depends(existing_project)]


async def _require_unused_path(projects: ProjectRepository, path: str, own_id: int | None = None) -> None:
    other = await projects.get_by_path(path)
    if other and other.id != own_id:
        raise HTTPException(409, f"This folder is already added as {other.name}")


@router.post("/", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(payload: ProjectCreate, projects: Projects):
    await _require_unused_path(projects, payload.repository_path)
    return await projects.create(payload)


@router.get("/", response_model=list[ProjectResponse])
async def list_projects(
    projects: Projects,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return await projects.list(limit, offset)


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(project: ExistingProject):
    return project


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(project: ExistingProject, payload: ProjectUpdate, projects: Projects):
    if payload.repository_path:
        await _require_unused_path(projects, payload.repository_path, project.id)
    return await projects.update(project, payload)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(project: ExistingProject, projects: Projects):
    await projects.delete(project)
