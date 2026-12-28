"""Background scan execution with cooperative cancellation.

A queued scan is claimed exactly once: the worker re-reads the row, moves it to
``running`` and runs the analysis outside any database transaction. Findings
and coverage are written in a short final transaction, so readers never see a
half-written scan.
"""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import delete, select, update

from app.core.config import Settings
from app.core.logging import redact_text
from app.db.models import ActiveScan, Scan, utcnow
from app.db.models import Finding as FindingModel
from app.db.session import Database
from app.scanners import execute_scan
from app.scanners.dependencies import VulnerabilityLookup
from app.scanners.types import Finding, ScanOutcome
from app.services.dismissals import apply_dismissals
from app.services.scans import (
    TERMINAL_STATUSES,
    build_scan_options,
    severity_counts,
)

logger = logging.getLogger(__name__)

MAX_ERROR_LENGTH = 240


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _elapsed_ms(created_at: datetime) -> int:
    return max(0, int((utcnow() - _as_utc(created_at)).total_seconds() * 1000))


def _finding_rows(findings: list[Finding]) -> list[FindingModel]:
    return [
        FindingModel(
            rule_id=finding.rule_id,
            title=finding.title,
            severity=finding.severity.value,
            category=finding.category,
            path=finding.path,
            line=finding.line,
            column=finding.column,
            snippet=finding.snippet,
            fingerprint=finding.fingerprint,
            confidence=finding.confidence,
            end_line=finding.end_line,
            end_column=finding.end_column,
            cwe=finding.cwe,
            remediation=finding.remediation,
            details=finding.details,
            dismissed=False,
        )
        for finding in findings
    ]


class ScanRunner:
    def __init__(
        self,
        database: Database,
        settings: Settings,
        *,
        max_workers: int | None = None,
        vulnerabilities: VulnerabilityLookup | None = None,
    ) -> None:
        self.vulnerabilities = vulnerabilities
        self.database = database
        self.settings = settings
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers or settings.scan_worker_threads,
            thread_name_prefix="securebox-scan",
        )
        self._cancel: dict[str, threading.Event] = {}
        self._lock = threading.Lock()
        self._closed = False

    # -- public API -----------------------------------------------------

    def submit(self, scan_id: str, root: Path) -> None:
        event = self._register(scan_id)
        try:
            self._executor.submit(self._execute, scan_id, root, event)
        except RuntimeError:
            self._unregister(scan_id)
            self._fail_now(scan_id, "Scan worker pool is not available.")
            raise

    def run_now(self, scan_id: str, root: Path) -> None:
        event = self._register(scan_id)
        self._execute(scan_id, root, event)

    def request_cancel(self, scan_id: str) -> bool:
        with self._lock:
            event = self._cancel.get(scan_id)
        if event is None:
            return False
        event.set()
        return True

    def recover_interrupted(self) -> int:
        """Fail scans left queued or running by a previous process."""
        with self.database.session() as session:
            rows = list(
                session.scalars(select(Scan).where(Scan.status.in_(("queued", "running")))).all()
            )
            now = utcnow()
            for scan in rows:
                scan.status = "failed"
                scan.error = "Scan was interrupted by a server restart."
                scan.error_code = "interrupted"
                scan.completed_at = now
                scan.duration_ms = _elapsed_ms(scan.created_at)
            session.execute(delete(ActiveScan))
        if rows:
            logger.warning(
                "scan.recovered",
                extra={"context": {"interrupted": len(rows)}},
            )
        return len(rows)

    def shutdown(self) -> None:
        self._closed = True
        with self._lock:
            events = list(self._cancel.values())
        for event in events:
            event.set()
        self._executor.shutdown(wait=True, cancel_futures=True)

    # -- worker ---------------------------------------------------------

    def _register(self, scan_id: str) -> threading.Event:
        if self._closed:
            raise RuntimeError("Scan runner is shut down.")
        event = threading.Event()
        with self._lock:
            self._cancel[scan_id] = event
        return event

    def _unregister(self, scan_id: str) -> None:
        with self._lock:
            self._cancel.pop(scan_id, None)

    def _execute(self, scan_id: str, root: Path, event: threading.Event) -> None:
        started = time.perf_counter()
        try:
            if not self._mark_running(scan_id, event):
                return
            outcome = execute_scan(
                root,
                build_scan_options(self.settings),
                vulnerabilities=self.vulnerabilities,
                should_cancel=event.is_set,
                on_progress=lambda processed, total: self._record_progress(
                    scan_id, processed, total
                ),
            )
            self._store_outcome(scan_id, outcome, event.is_set())
        except Exception as exc:  # Recorded, never re-raised to a request.
            logger.exception(
                "scan.failed",
                extra={
                    "context": {
                        "scan_id": scan_id,
                        "duration_ms": int((time.perf_counter() - started) * 1000),
                    }
                },
            )
            self._store_failure(scan_id, exc)
        finally:
            self._unregister(scan_id)

    def _mark_running(self, scan_id: str, event: threading.Event) -> bool:
        with self.database.session() as session:
            scan = session.get(Scan, scan_id, with_for_update=True)
            if scan is None:
                return False
            if scan.status != "queued":
                session.execute(delete(ActiveScan).where(ActiveScan.scan_id == scan_id))
                return False
            if event.is_set() or scan.cancel_requested_at is not None:
                scan.status = "cancelled"
                scan.cancelled_at = utcnow()
                scan.completed_at = utcnow()
                scan.duration_ms = _elapsed_ms(scan.created_at)
                scan.error = None
                session.execute(delete(ActiveScan).where(ActiveScan.scan_id == scan_id))
                return False
            scan.status = "running"
            scan.started_at = utcnow()
            scan.error = None
            scan.error_code = None
            return True

    def _record_progress(self, scan_id: str, processed: int, total: int) -> None:
        try:
            with self.database.session() as session:
                session.execute(
                    update(Scan)
                    .where(Scan.id == scan_id, Scan.status == "running")
                    .values(files_scanned=processed, files_discovered=total)
                )
        except Exception:  # pragma: no cover - progress is best effort
            logger.debug("scan.progress_failed", extra={"context": {"scan_id": scan_id}})

    def _store_outcome(self, scan_id: str, outcome: ScanOutcome, cancel_requested: bool) -> None:
        coverage = outcome.coverage
        with self.database.session() as session:
            scan = session.get(Scan, scan_id)
            if scan is None:
                return
            cancelled = (
                cancel_requested or outcome.cancelled or scan.cancel_requested_at is not None
            )
            scan.status = "cancelled" if cancelled else "completed"
            scan.completed_at = utcnow()
            if cancelled:
                scan.cancelled_at = utcnow()
            if scan.project is not None and scan.project.import_note:
                coverage.note(scan.project.import_note)
            scan.duration_ms = _elapsed_ms(scan.created_at)
            scan.files_discovered = coverage.files_discovered
            scan.files_scanned = coverage.files_scanned
            scan.files_skipped = coverage.files_skipped
            scan.coverage = coverage.as_dict()
            scan.findings = _finding_rows(outcome.findings)
            apply_dismissals(session, scan.project_id, scan.findings)
            visible = scan.open_findings
            scan.findings_count = len(visible)
            scan.dismissed_count = len(scan.findings) - len(visible)
            scan.severity_counts = severity_counts(visible)
            scan.error = None
            scan.error_code = None
            session.execute(delete(ActiveScan).where(ActiveScan.scan_id == scan_id))

    def _store_failure(self, scan_id: str, exc: BaseException) -> None:
        detail = redact_text(str(exc)).strip()
        message = "Scan failed during analysis."
        if detail:
            message = f"{message} {detail[:MAX_ERROR_LENGTH]}"
        with self.database.session() as session:
            scan = session.get(Scan, scan_id)
            if scan is None or scan.status in TERMINAL_STATUSES:
                session.execute(delete(ActiveScan).where(ActiveScan.scan_id == scan_id))
                return
            scan.status = "failed"
            scan.error = message
            scan.error_code = type(exc).__name__[:64]
            scan.completed_at = utcnow()
            scan.duration_ms = _elapsed_ms(scan.created_at)
            session.execute(delete(ActiveScan).where(ActiveScan.scan_id == scan_id))

    def _fail_now(self, scan_id: str, message: str) -> None:
        with self.database.session() as session:
            scan = session.get(Scan, scan_id)
            if scan is None or scan.status in TERMINAL_STATUSES:
                return
            scan.status = "failed"
            scan.error = message
            scan.error_code = "worker_unavailable"
            scan.completed_at = utcnow()
            scan.duration_ms = _elapsed_ms(scan.created_at)
            session.execute(delete(ActiveScan).where(ActiveScan.scan_id == scan_id))
