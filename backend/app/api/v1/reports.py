from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.models.all_models import Finding, Scan, ScanStatus
from app.services.reports.generator import ReportGenerator

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/{scan_id}/{format}")
async def get_report(
    scan_id: int, format: Literal["json", "md", "sarif"], db: Annotated[AsyncSession, Depends(get_db)]
):
    scan = await db.get(Scan, scan_id)
    if not scan:
        raise HTTPException(404, "Scan not found")
    if scan.status != ScanStatus.COMPLETED:
        raise HTTPException(409, "This scan has not completed, so there is no report")
    findings = (await db.execute(select(Finding).where(Finding.scan_id == scan_id))).scalars().all()
    report = ReportGenerator(scan, findings)
    content, media_type = {
        "json": (report.to_json, "application/json"),
        "md": (report.to_markdown, "text/markdown"),
        "sarif": (report.to_sarif, "application/sarif+json"),
    }[format]
    return Response(content(), media_type=media_type)
