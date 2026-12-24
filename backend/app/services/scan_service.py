import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import async_session_factory
from app.models.all_models import Finding, Project, Scan, ScanStatus
from app.services.scanner.orchestrator import RepoScanner

logger = logging.getLogger("securebox.scan_service")


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ScanInProgressError(Exception):
    pass


class ScanService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def start_scan(self, project: Project) -> Scan:
        """Record a new scan. The caller schedules execute_scan to run it."""
        running = await self.db.execute(
            select(Scan.id).where(Scan.project_id == project.id, Scan.status == ScanStatus.RUNNING)
        )
        if running.first():
            raise ScanInProgressError
        scan = Scan(
            project_id=project.id,
            scan_type="repository_full",
            status=ScanStatus.RUNNING,
            started_at=_now(),
        )
        self.db.add(scan)
        await self.db.commit()
        await self.db.refresh(scan)
        return scan


async def execute_scan(scan_id: int, repository_path: str) -> None:
    """Runs after the request has ended, so it opens its own database sessions."""
    try:
        # Reading files blocks; keep it off the event loop.
        result = await asyncio.to_thread(RepoScanner(repository_path).run_full_scan)
        async with async_session_factory() as db:
            scan = await db.get(Scan, scan_id)
            if scan is None:  # The project was deleted meanwhile.
                return
            scan.status = ScanStatus.COMPLETED
            scan.completed_at = _now()
            scan.coverage = result.coverage
            scan.summary = result.summary
            db.add_all(Finding(scan_id=scan_id, **row) for row in result.findings)
            await db.commit()
    except Exception as e:
        logger.error("Scan %s failed", scan_id, exc_info=True)
        reason = str(e) if isinstance(e, FileNotFoundError) else "Unexpected error, see the server log"
        await _fail(Scan.id == scan_id, reason)


async def fail_interrupted_scans() -> None:
    """Scans do not survive a restart; without this they would show as running forever."""
    await _fail(Scan.status == ScanStatus.RUNNING, "The server stopped during this scan")


async def _fail(condition, reason: str) -> None:
    async with async_session_factory() as db:
        await db.execute(
            update(Scan).where(condition).values(status=ScanStatus.FAILED, completed_at=_now(), summary=reason)
        )
        await db.commit()
