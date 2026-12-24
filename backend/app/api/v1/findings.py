from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.models.all_models import Finding, Scan, ScanStatus
from app.schemas.finding import FindingResponse

router = APIRouter(prefix="/findings", tags=["findings"])


@router.get("/", response_model=list[FindingResponse])
async def list_findings(db: Annotated[AsyncSession, Depends(get_db)], project_id: int | None = None):
    """Findings from each project's latest completed scan, most severe first."""
    latest = select(func.max(Scan.id)).where(Scan.status == ScanStatus.COMPLETED).group_by(Scan.project_id)
    severity = case({"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}, value=Finding.severity, else_=4)
    query = (
        select(Finding, Scan.project_id)
        .join(Scan)
        .where(Finding.scan_id.in_(latest))
        .order_by(severity, Finding.id)
    )
    if project_id is not None:
        query = query.where(Scan.project_id == project_id)
    columns = [c.key for c in Finding.__table__.columns if c.key in FindingResponse.model_fields]
    return [
        FindingResponse(project_id=pid, **{c: getattr(finding, c) for c in columns})
        for finding, pid in (await db.execute(query)).all()
    ]
