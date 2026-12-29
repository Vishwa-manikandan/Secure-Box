"""Managed copies of user code on disk.

Each user has a private directory below ``projects_root``. Directories are only
replaced or removed while no scan is reading them.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ProjectScanActiveError, ScanTargetError
from app.core.paths import is_within, scan_target_key
from app.db.models import ActiveScan, Project, Scan
from app.services.scans import TERMINAL_STATUSES


def user_root(settings: Settings, owner_id: int) -> Path:
    return settings.resolved_projects_root / f"u{owner_id}"


def project_source(project: Project, settings: Settings) -> Path:
    """Return the stored copy of a project, checking it is a managed directory."""
    path = Path(project.repository_path).resolve(strict=False)
    if not is_within(path, user_root(settings, project.owner_id)):
        raise ScanTargetError("This project has no stored copy. Import it again.")
    if not path.is_dir():
        raise ScanTargetError("The stored copy of this project is missing. Import it again.")
    return path


def replace_directory(prepared: Path, destination: Path) -> None:
    """Move ``prepared/repo`` to ``destination``, restoring the old copy on failure."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    backup: Path | None = None
    if destination.exists():
        backup = destination.with_name(f"{destination.name}.old-{uuid4().hex}")
        destination.rename(backup)
    try:
        (prepared / "repo").rename(destination)
    except OSError:
        if backup is not None and not destination.exists():
            backup.rename(destination)
        raise
    finally:
        shutil.rmtree(prepared, ignore_errors=True)
    if backup is not None:
        shutil.rmtree(backup, ignore_errors=True)


def active_scan_id(session: Session, destination: Path, project_id: int | None) -> str | None:
    lock = session.scalar(
        select(ActiveScan).where(ActiveScan.target_key == scan_target_key(destination))
    )
    if lock is not None:
        locked = session.get(Scan, lock.scan_id)
        if locked is not None and locked.status not in TERMINAL_STATUSES:
            return locked.id
    if project_id is None:
        return None
    active = session.scalar(
        select(Scan)
        .where(Scan.project_id == project_id, Scan.status.not_in(TERMINAL_STATUSES))
        .order_by(Scan.created_at.desc())
    )
    return active.id if active is not None else None


def ensure_target_idle(
    session: Session, destination: Path, *, project_id: int | None = None
) -> None:
    """Refuse to move files while a scan of this target is queued or running."""
    session.expire_all()
    scan_id = active_scan_id(session, destination, project_id)
    if scan_id is not None:
        raise ProjectScanActiveError(
            "A scan of this project is queued or running. Wait for it to finish "
            "or cancel it before changing the project.",
            details={"scanId": scan_id},
        )
