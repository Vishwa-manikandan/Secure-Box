"""Scan application service: creation, lifecycle control and queries."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import (
    DuplicateScanError,
    ScanNotCancellableError,
    ScanNotFoundError,
)
from app.core.paths import resolve_scan_target, scan_target_key
from app.db.models import ActiveScan, Scan, utcnow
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


class ScanService:
    def __init__(
        self, session: Session, settings: Settings, runner: ScanRunnerProtocol | None = None
    ) -> None:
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
        resolved = resolve_scan_target(target, self.settings.resolved_scan_roots)
        if self.runner is None:
            raise RuntimeError("A scan runner is required to create a scan.")

        key = scan_target_key(resolved)
        self._release_stale_lock(key)

        created = utcnow()
        scan = Scan(
            id=str(uuid4()),
            label=label.strip() if label and label.strip() else None,
            target=target.strip(),
            target_name=resolved.name or resolved.as_posix(),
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
            extra={"context": {"scan_id": scan.id, "target": scan.target, "wait": wait}},
        )
        if wait:
            self.runner.run_now(scan.id, resolved)
            self.session.expire_all()
        else:
            self.runner.submit(scan.id, resolved)
        return self.get(scan.id)

    def cancel(self, scan_id: str) -> Scan:
        scan = self.session.get(Scan, scan_id, populate_existing=True)
        if scan is None:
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
        if scan is None:
            raise ScanNotFoundError(f"Scan {scan_id} was not found.")
        return scan

    def history(self, limit: int, offset: int) -> tuple[list[Scan], int]:
        total = self.session.scalar(select(func.count()).select_from(Scan)) or 0
        rows = self.session.scalars(
            select(Scan)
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
