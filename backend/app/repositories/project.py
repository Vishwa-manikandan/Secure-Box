from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.all_models import Project
from app.schemas.project import ProjectCreate, ProjectUpdate


class ProjectRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, data: ProjectCreate) -> Project:
        project = Project(**data.model_dump())
        self.session.add(project)
        await self.session.commit()
        await self.session.refresh(project)
        return project

    async def get(self, id: int) -> Project | None:
        return await self.session.get(Project, id)

    async def get_by_path(self, path: str) -> Project | None:
        result = await self.session.execute(select(Project).where(Project.repository_path == path))
        return result.scalars().first()

    async def list(self, limit: int = 100, offset: int = 0) -> Sequence[Project]:
        result = await self.session.execute(
            select(Project).order_by(Project.id).offset(offset).limit(limit)
        )
        return result.scalars().all()

    async def update(self, project: Project, data: ProjectUpdate) -> Project:
        for key, value in data.model_dump(exclude_none=True).items():
            setattr(project, key, value)
        await self.session.commit()
        await self.session.refresh(project)
        return project

    async def delete(self, project: Project) -> None:
        await self.session.delete(project)
        await self.session.commit()
