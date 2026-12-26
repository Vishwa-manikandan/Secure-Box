"""Dashboard summary."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import SessionDep, UserDep
from app.schemas.overview import Overview, OverviewProjectPage
from app.services.overview import OverviewService

router = APIRouter(tags=["overview"])


@router.get("/overview", response_model=Overview)
def get_overview(session: SessionDep, user: UserDep) -> Overview:
    return OverviewService(session, owner_id=user.id).build()


@router.get("/overview/projects", response_model=OverviewProjectPage)
def get_overview_projects(
    session: SessionDep,
    user: UserDep,
    limit: int = Query(default=24, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    q: str = Query(default="", max_length=200),
) -> OverviewProjectPage:
    return OverviewService(session, owner_id=user.id).projects(limit=limit, offset=offset, query=q)
