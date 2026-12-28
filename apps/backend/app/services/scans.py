"""Scan application service: creation, lifecycle control and queries."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from sqlalchemy import case, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, defer, joinedload

from app.core.config import Settings
from app.core.errors import (
    DuplicateScanError,
    LocalScanDisabledError,
    ScanNotCancellableError,
    ScanNotFoundError,
    ScanTargetError,
)
from app.core.paths import is_within, resolve_scan_target, scan_target_key
from app.db.models import ActiveScan, Project, Scan, utcnow
from app.db.models import Finding as FindingModel
from app.scanners.types import ScanOptions, Severity

logger = logging.getLogger(__name__)

SEVERITIES = tuple(severity.value for severity in Severity)
TERMINAL_STATUSES = ("completed", "failed", "cancelled")


class ScanRunnerProtocol(Protocol):
    """The background executor, injected so the service stays testable."""

    def submit(self, scan_id: str, root: Path) -> None: ...

    def run_now(self, scan_id: str, root: Path) -> None: ...

    def request_cancel(self, scan_id: str) -> bool: ...


def build_scan_options(settings: Settings) -> ScanOptions:
    return ScanOptions(
        max_file_bytes=settings.max_file_bytes,
        max_files=settings.max_files,
        max_scan_seconds=settings.max_scan_seconds,
        max_findings=settings.max_findings,
        max_skipped_entries=settings.max_skipped_entries,
        max_inventory_entries=settings.max_inventory_entries,
    )


def severity_counts(findings: list[FindingModel]) -> dict[str, int]:
    counts = dict.fromkeys(SEVERITIES, 0)
    for finding in findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1
    return counts


def resolve_local_target(target: str, settings: Settings) -> Path:
    """Resolve a path on the server, never inside another user's stored code."""
    if not settings.local_scan_enabled:
        raise LocalScanDisabledError(
            "Scanning folders on the server is turned off. Import a repository or upload a ZIP."
        )
    resolved = resolve_scan_target(target, settings.resolved_scan_roots)
    managed = (settings.resolved_projects_root, settings.resolved_workspace_root)
    if any(is_within(resolved, root) for root in managed):
        raise ScanTargetError("Target is outside the configured scan roots.")
    return resolved


class ScanService:
    """Scans of one user. Rows of other users behave as if they do not exist."""

    def __init__(
        self,
        session: Session,
        settings: Settings,
        runner: ScanRunnerProtocol | None = None,
        *,
        owner_id: int,
    ) -> None:
        self.owner_id = owner_id
        self.session = session
        self.settings = settings
        self.runner = runner

    def create(
        self,
        target: str,
        label: str | None = None,
        *,
        wait: bool = False,
        commit_sha: str | None = None,
        branch: str | None = None,
    ) -> Scan:
        return self._create(
            resolve_local_target(target, self.settings),
            target=target.strip(),
            label=label,
            wait=wait,
            commit_sha=commit_sha,
            branch=branch,
        )

    def create_for_project(
        self,
        project: Project,
        label: str | None = None,
        *,
        branch: str | None = None,
    ) -> Scan:
        """Scan the stored copy of a project this user owns."""
        if project.owner_id != self.owner_id:
            raise ScanNotFoundError("The project was not found.")
        path = Path(project.repository_path)
        return self._create(
            path,
            target=project.repository_path,
            label=label or project.name,
            commit_sha=project.last_commit_sha,
            branch=branch,
            project=project,
        )

    def _create(
        self,
        resolved: Path,
        *,
        target: str,
        label: str | None,
        wait: bool = False,
        commit_sha: str | None = None,
        branch: str | None = None,
        project: Project | None = None,
    ) -> Scan:
        if self.runner is None:
            raise RuntimeError("A scan runner is required to create a scan.")

        key = scan_target_key(resolved)
        self._release_stale_lock(key)

        created = utcnow()
        scan = Scan(
            id=str(uuid4()),
            owner_id=self.owner_id,
            project_id=project.id if project is not None else None,
            label=label.strip()[:200] if label and label.strip() else None,
            target=target,
            target_name=(
                project.name if project is not None else resolved.name or resolved.as_posix()
            ),
            status="queued",
            commit_sha=(commit_sha or "").strip()[:64] or None,
            branch=(branch or "").strip()[:255] or None,
            created_at=created,
            queued_at=created,
        )
        self.session.add(scan)
        self.session.flush()
        self.session.add(ActiveScan(target_key=key, scan_id=scan.id))
        try:
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            existing = self.session.scalar(select(ActiveScan).where(ActiveScan.target_key == key))
            raise DuplicateScanError(
                "A scan for this target is already queued or running.",
                details={"scanId": existing.scan_id if existing is not None else None},
            ) from exc

        logger.info(
            "scan.queued",
            extra={"context": {"scan_id": scan.id, "wait": wait}},
        )
        if wait:
            self.runner.run_now(scan.id, resolved)
            self.session.expire_all()
        else:
            self.runner.submit(scan.id, resolved)
        return self.get(scan.id)

    def cancel(self, scan_id: str) -> Scan:
        scan = self.session.get(Scan, scan_id, populate_existing=True)
        if scan is None or scan.owner_id != self.owner_id:
            raise ScanNotFoundError(f"Scan {scan_id} was not found.")
        if scan.status in TERMINAL_STATUSES:
            raise ScanNotCancellableError(
                "Scan has already finished and cannot be cancelled.",
                details={"status": scan.status},
            )

        now = utcnow()
        if scan.status == "queued":
            scan.status = "cancelled"
            scan.cancelled_at = now
            scan.completed_at = now
            scan.duration_ms = max(0, int((now - _as_utc(scan.created_at)).total_seconds() * 1000))
            scan.error = None
            self.session.execute(delete(ActiveScan).where(ActiveScan.scan_id == scan_id))
            self.session.commit()
        elif scan.cancel_requested_at is None:
            scan.cancel_requested_at = now
            self.session.commit()

        if self.runner is not None:
            self.runner.request_cancel(scan_id)
        logger.info("scan.cancel", extra={"context": {"scan_id": scan_id}})
        return self.get(scan_id)

    def get(self, scan_id: str) -> Scan:
        scan = self.session.get(Scan, scan_id)
        if scan is None or scan.owner_id != self.owner_id:
            raise ScanNotFoundError(f"Scan {scan_id} was not found.")
        return scan

    def findings(
        self,
        scan_id: str,
        *,
        severity: str = "all",
        query: str = "",
        fingerprint: str | None = None,
        limit: int,
        offset: int,
    ) -> tuple[list[FindingModel], int]:
        """One page of a scan's findings, most severe first."""
        filters = [FindingModel.scan_id == self.get(scan_id).id]
        if fingerprint is not None:
            filters.append(FindingModel.fingerprint == fingerprint)
        filters.append(FindingModel.dismissed.is_(severity == "ignored"))
        if severity == "urgent":
            filters.append(FindingModel.severity.in_(("critical", "high")))
        elif severity not in {"all", "ignored"}:
            filters.append(FindingModel.severity == severity)
        columns = (FindingModel.title, FindingModel.path, FindingModel.rule_id, FindingModel.cwe)
        for word in query.split()[:10]:
            filters.append(or_(*(column.icontains(word, autoescape=True) for column in columns)))
        total = self.session.scalar(select(func.count()).select_from(FindingModel).where(*filters))
        rank = case(
            {name: position for position, name in enumerate(SEVERITIES)},
            value=FindingModel.severity,
            else_=len(SEVERITIES),
        )
        rows = self.session.scalars(
            select(FindingModel)
            .where(*filters)
            .order_by(rank, FindingModel.id)
            .limit(limit)
            .offset(offset)
        ).all()
        return [*rows], int(total or 0)

    def history(
        self, limit: int, offset: int, *, project_id: int | None = None
    ) -> tuple[list[Scan], int]:
        filters = [Scan.owner_id == self.owner_id]
        if project_id is not None:
            filters.append(Scan.project_id == project_id)
        total = self.session.scalar(select(func.count()).select_from(Scan).where(*filters)) or 0
        rows = self.session.scalars(
            select(Scan)
            .where(*filters)
            .options(joinedload(Scan.project), defer(Scan.coverage))
            .order_by(Scan.created_at.desc(), Scan.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return list(rows), int(total)

    def _release_stale_lock(self, key: str) -> None:
        """Drop a lock whose scan already finished, so a target never deadlocks."""
        lock = self.session.scalar(select(ActiveScan).where(ActiveScan.target_key == key))
        if lock is None:
            return
        existing = self.session.get(Scan, lock.scan_id)
        if existing is not None and existing.status not in TERMINAL_STATUSES:
            raise DuplicateScanError(
                "A scan for this target is already queued or running.",
                details={"scanId": existing.id},
            )
        self.session.delete(lock)
        self.session.flush()


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
