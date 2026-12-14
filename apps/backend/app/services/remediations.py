"""Remediation lifecycle: propose, approve, apply in isolation, verify, roll back."""

from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import (
    DuplicateRemediationError,
    RemediationError,
    RemediationFindingNotFoundError,
    RemediationNotFoundError,
    RemediationStateError,
)
from app.core.logging import redact_text
from app.core.paths import resolve_scan_target
from app.db.models import Finding as FindingModel
from app.db.models import Remediation, Scan, utcnow
from app.remediation.ai import AIExplainer
from app.remediation.planner import FileChange, build_proposal
from app.remediation.workspace import apply_changes, prepare_workspace, restore_changes
from app.scanners.confidential import scan_file_sensitivity, scan_for_confidential
from app.scanners.dependencies import scan_for_dependencies
from app.scanners.patterns import scan_for_patterns
from app.scanners.secrets import scan_for_secrets

logger = logging.getLogger(__name__)

MAX_PATCH_FILES = 5
MAX_ERROR_LENGTH = 300
TEST_OUTPUT_LIMIT = 2000


def _safe_error(exc: BaseException) -> str:
    detail = redact_text(str(exc)).strip()
    return detail[:MAX_ERROR_LENGTH] or type(exc).__name__


def _subprocess_env() -> dict[str, str]:
    keys = (
        "PATH",
        "SYSTEMROOT",
        "TEMP",
        "TMP",
        "HOME",
        "USERPROFILE",
        "LANG",
        "LC_ALL",
        "PYTHONPATH",
        "VIRTUAL_ENV",
    )
    return {key: os.environ[key] for key in keys if key in os.environ}


class RemediationService:
    def __init__(self, session: Session, settings: Settings) -> None:
        self.session = session
        self.settings = settings

    # -- propose --------------------------------------------------------

    def propose(self, scan_id: str, fingerprint: str) -> Remediation:
        scan = self.session.get(Scan, scan_id)
        if scan is None:
            raise RemediationNotFoundError(f"Scan {scan_id} was not found.")
        finding = self.session.scalar(
            select(FindingModel).where(
                FindingModel.scan_id == scan_id,
                FindingModel.fingerprint == fingerprint,
            )
        )
        if finding is None:
            raise RemediationFindingNotFoundError(
                "No finding with that fingerprint belongs to this scan."
            )

        target = resolve_scan_target(scan.target, self.settings.resolved_scan_roots)
        file_path = target if target.is_file() else target / finding.path
        if not file_path.is_file():
            raise RemediationError("The affected file is no longer available.")
        if file_path.stat().st_size > self.settings.max_file_bytes:
            raise RemediationError("The affected file is larger than the scan limit.")
        text = file_path.read_text(encoding="utf-8", errors="replace")

        ai_text = AIExplainer(self.settings).explain(finding)
        proposal = build_proposal(finding, text, ai_text)
        record = Remediation(
            id=str(uuid4()),
            scan_id=scan_id,
            finding_id=finding.id,
            fingerprint=finding.fingerprint,
            rule_id=finding.rule_id,
            path=finding.path,
            status="proposed",
            explanation=proposal.explanation,
            impact=proposal.impact,
            patch=proposal.patch,
            manual_steps=list(proposal.manual_steps),
            files=[
                {"path": change.path, "original": change.original, "updated": change.updated}
                for change in proposal.changes[:MAX_PATCH_FILES]
            ],
            generated_by="ai" if ai_text is not None else "rule-engine",
        )
        self.session.add(record)
        try:
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            raise DuplicateRemediationError(
                "A remediation was already proposed for this finding."
            ) from exc
        logger.info(
            "remediation.proposed",
            extra={
                "context": {
                    "remediation_id": record.id,
                    "rule_id": record.rule_id,
                    "has_patch": record.patch is not None,
                }
            },
        )
        return record

    # -- approve --------------------------------------------------------

    def approve(self, remediation_id: str) -> Remediation:
        record = self._locked(remediation_id)
        if record.status != "proposed":
            raise RemediationStateError(
                "Only a proposed remediation can be approved.",
                details={"status": record.status},
            )
        if not record.patch:
            raise RemediationStateError(
                "No automatic patch is available. Follow the manual steps instead."
            )
        record.status = "approved"
        record.approved_at = utcnow()
        record.error = None
        self.session.commit()
        return record

    # -- apply + verify -------------------------------------------------

    def apply(self, remediation_id: str) -> Remediation:
        record = self._locked(remediation_id)
        if record.status != "approved":
            raise RemediationStateError(
                "Approval is required before a patch can be applied.",
                details={"status": record.status},
            )
        scan = self.session.get(Scan, record.scan_id)
        if scan is None:
            raise RemediationNotFoundError("The scan for this remediation was not found.")
        changes = self._changes(record)
        if not changes:
            raise RemediationStateError("This remediation has no patch to apply.")

        target = resolve_scan_target(scan.target, self.settings.resolved_scan_roots)
        repo: Path | None = None
        try:
            repo = prepare_workspace(
                target,
                self.settings.resolved_workspace_root,
                record.id,
                max_files=self.settings.max_workspace_files,
                max_bytes=self.settings.max_workspace_bytes,
            )
            apply_changes(repo, changes)
        except Exception as exc:
            self._restore_if_possible(repo, changes)
            record.status = "failed"
            record.error = _safe_error(exc)
            self.session.commit()
            raise RemediationError(
                "The patch could not be applied in the isolated workspace.",
                details={"reason": record.error},
            ) from exc

        record.status = "applied"
        record.applied_at = utcnow()
        record.workspace_path = str(repo)
        record.error = None
        self.session.commit()

        verification = self._verify(repo, record, changes)
        record.verification = verification
        if verification["passed"]:
            record.status = "verified"
            record.verified_at = utcnow()
            record.error = None
            logger.info("remediation.verified", extra={"context": {"remediation_id": record.id}})
        else:
            restore_changes(repo, changes)
            record.status = "rolled_back"
            record.rolled_back_at = utcnow()
            record.error = "Verification failed; the original files were restored."
            logger.warning(
                "remediation.rolled_back",
                extra={"context": {"remediation_id": record.id}},
            )
        self.session.commit()
        return record

    def _verify(
        self, repo: Path, record: Remediation, changes: tuple[FileChange, ...]
    ) -> dict[str, object]:
        rescanned: list[str] = []
        remaining: list[str] = []
        for change in changes:
            path = repo / change.path
            if not path.is_file():
                remaining.append(f"missing:{change.path}")
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            rescanned.append(change.path)
            findings = scan_file_sensitivity(change.path)
            findings.extend(scan_for_secrets(change.path, text))
            findings.extend(scan_for_patterns(change.path, text))
            findings.extend(scan_for_confidential(change.path, text))
            findings.extend(scan_for_dependencies(change.path, text))
            remaining.extend(
                f"{change.path}:{item.line}" for item in findings if item.rule_id == record.rule_id
            )

        result: dict[str, object] = {
            "rescannedFiles": rescanned,
            "remainingFindings": remaining,
            "testsRun": False,
            "testExitCode": None,
            "testOutput": "",
            "testTimedOut": False,
            "passed": not remaining,
        }

        command = list(self.settings.remediation_test_command)
        if not command:
            result["note"] = "No test command configured; only the rescan was run."
            return result
        try:
            completed = subprocess.run(
                command,
                cwd=repo,
                capture_output=True,
                text=True,
                timeout=self.settings.remediation_test_timeout_seconds,
                shell=False,
                env=_subprocess_env(),
            )
        except subprocess.TimeoutExpired:
            result.update(
                {
                    "testsRun": True,
                    "testTimedOut": True,
                    "testOutput": "Test command timed out.",
                    "passed": False,
                }
            )
            return result
        except OSError as exc:
            result.update(
                {
                    "testsRun": True,
                    "testOutput": redact_text(str(exc))[:TEST_OUTPUT_LIMIT],
                    "passed": False,
                }
            )
            return result

        output = f"{completed.stdout}\n{completed.stderr}".strip()
        result.update(
            {
                "testsRun": True,
                "testExitCode": completed.returncode,
                "testOutput": redact_text(output)[-TEST_OUTPUT_LIMIT:],
            }
        )
        if completed.returncode != 0:
            result["passed"] = False
        return result

    # -- rollback -------------------------------------------------------

    def rollback(self, remediation_id: str) -> Remediation:
        record = self._locked(remediation_id)
        if record.status == "rolled_back":
            return record
        if record.status not in {"applied", "verified"}:
            raise RemediationStateError(
                "Only an applied or verified remediation can be rolled back.",
                details={"status": record.status},
            )
        if not record.workspace_path:
            raise RemediationStateError("This remediation has no workspace to restore.")
        repo = Path(record.workspace_path)
        if not repo.is_dir():
            raise RemediationStateError("The isolated workspace is no longer available.")
        restore_changes(repo, self._changes(record))
        record.status = "rolled_back"
        record.rolled_back_at = utcnow()
        record.error = None
        self.session.commit()
        logger.info("remediation.rollback", extra={"context": {"remediation_id": record.id}})
        return record

    # -- queries and helpers -------------------------------------------

    def get(self, remediation_id: str) -> Remediation:
        record = self.session.get(Remediation, remediation_id)
        if record is None:
            raise RemediationNotFoundError(f"Remediation {remediation_id} was not found.")
        return record

    def history(
        self, limit: int, offset: int, scan_id: str | None = None
    ) -> tuple[list[Remediation], int]:
        count_query = select(func.count()).select_from(Remediation)
        rows_query = select(Remediation)
        if scan_id:
            count_query = count_query.where(Remediation.scan_id == scan_id)
            rows_query = rows_query.where(Remediation.scan_id == scan_id)
        total = self.session.scalar(count_query) or 0
        rows = self.session.scalars(
            rows_query.order_by(Remediation.created_at.desc(), Remediation.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return list(rows), int(total)

    def _locked(self, remediation_id: str) -> Remediation:
        record = self.session.get(Remediation, remediation_id, with_for_update=True)
        if record is None:
            raise RemediationNotFoundError(f"Remediation {remediation_id} was not found.")
        return record

    @staticmethod
    def _changes(record: Remediation) -> tuple[FileChange, ...]:
        return tuple(
            FileChange(
                path=str(item["path"]),
                original=str(item["original"]),
                updated=str(item["updated"]),
                diff="",
            )
            for item in record.files or []
        )

    @staticmethod
    def _restore_if_possible(repo: Path | None, changes: tuple[FileChange, ...]) -> None:
        if repo is None:
            return
        try:
            restore_changes(repo, changes)
        except Exception:  # pragma: no cover - best effort during failure
            logger.exception("remediation.restore_failed")
