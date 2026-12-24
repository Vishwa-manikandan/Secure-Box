"""Dashboard summary."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import SessionDep, UserDep
from app.schemas.overview import Overview
from app.services.overview import OverviewService

router = APIRouter(tags=["overview"])


@router.get("/overview", response_model=Overview)
def get_overview(session: SessionDep, user: UserDep) -> Overview:
    return OverviewService(session, owner_id=user.id).build()
