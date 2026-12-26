from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.models.all_models import Project, Scan
from app.schemas.scan import ScanCreate, ScanResponse
from app.services.scan_service import ScanInProgressError, ScanService, execute_scan

router = APIRouter(prefix="/scans", tags=["scans"])
DB = Annotated[AsyncSession, Depends(get_db)]


@router.post("/", response_model=ScanResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_scan(payload: ScanCreate, background: BackgroundTasks, db: DB):
    project = await db.get(Project, payload.project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    try:
        scan = await ScanService(db).start_scan(project)
    except ScanInProgressError:
        raise HTTPException(409, "A scan of this project is already running")
    background.add_task(execute_scan, scan.id, project.source_type, project.repository_path)
    return scan


@router.get("/", response_model=list[ScanResponse])
async def list_scans(db: DB, project_id: int | None = None):
    """Newest first."""
    query = select(Scan).order_by(Scan.id.desc())
    if project_id is not None:
        query = query.where(Scan.project_id == project_id)
    return (await db.execute(query)).scalars().all()


@router.get("/{scan_id}", response_model=ScanResponse)
async def get_scan(scan_id: int, db: DB):
    scan = await db.get(Scan, scan_id)
    if not scan:
        raise HTTPException(404, "Scan not found")
    return scan
