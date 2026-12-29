"""Remediation lifecycle: propose, approve, apply in isolation, verify, roll back."""

from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, defer, joinedload

from app.core.config import Settings
from app.core.errors import (
    DuplicateRemediationError,
    RemediationError,
    RemediationFindingNotFoundError,
    RemediationNotFoundError,
    RemediationStateError,
)
from app.core.logging import redact_text
from app.db.models import Finding as FindingModel
from app.db.models import Project, Remediation, Scan, utcnow
from app.remediation.ai import AIExplainer
from app.remediation.planner import FileChange, build_proposal
from app.remediation.workspace import (
    apply_changes,
    prepare_workspace,
    read_source,
    restore_changes,
)
from app.scanners.confidential import scan_file_sensitivity, scan_for_confidential
from app.scanners.dependencies import (
    PACKAGE_RULE,
    VulnerabilityDatabaseError,
    VulnerabilityLookup,
    find_vulnerable_packages,
)
from app.scanners.packages import is_lockfile, read_packages
from app.scanners.patterns import scan_for_patterns
from app.scanners.secrets import scan_for_secrets
from app.services.project_storage import project_source
from app.services.scans import resolve_local_target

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
    def __init__(
        self,
        session: Session,
        settings: Settings,
        *,
        owner_id: int,
        vulnerabilities: VulnerabilityLookup | None = None,
    ) -> None:
        self.vulnerabilities = vulnerabilities
        self.session = session
        self.settings = settings
        self.owner_id = owner_id

    def _scan(self, scan_id: str) -> Scan:
        scan = self.session.get(Scan, scan_id)
        if scan is None or scan.owner_id != self.owner_id:
            raise RemediationNotFoundError(f"Scan {scan_id} was not found.")
        return scan

    def _source(self, scan: Scan) -> Path:
        """Folder or file this scan read, provided it is still the same version."""
        if scan.project_id is None:
            return resolve_local_target(scan.target, self.settings)
        project = self.session.get(Project, scan.project_id)
        if project is None:
            raise RemediationError("The project of this scan was deleted.")
        if project.last_commit_sha != scan.commit_sha:
            raise RemediationError(
                "The code changed after this scan. Open the newest scan to propose a fix."
            )
        return project_source(project, self.settings)

    # -- propose --------------------------------------------------------

    def propose(self, scan_id: str, fingerprint: str) -> Remediation:
        scan = self._scan(scan_id)
        finding = self.session.scalar(
            select(FindingModel)
            .where(
                FindingModel.scan_id == scan_id,
                FindingModel.fingerprint == fingerprint,
            )
            .order_by(FindingModel.id)
            .limit(1)
        )
        if finding is None:
            raise RemediationFindingNotFoundError(
                "No finding with that fingerprint belongs to this scan."
            )

        self._clear_finished(scan_id, fingerprint)
        target = self._source(scan)
        file_path = target if target.is_file() else target / finding.path
        if not file_path.is_file():
            raise RemediationError("The affected file is no longer available.")
        if is_lockfile(finding.path) and finding.category == "dependency":
            text = ""  # Never patched by hand, and possibly very large.
        elif file_path.stat().st_size > self.settings.max_file_bytes:
            raise RemediationError("The affected file is larger than the scan limit.")
        else:
            text = read_source(file_path)

        ai_text = AIExplainer(self.settings).explain(finding)
        proposal = build_proposal(finding, text, ai_text)
        record = Remediation(
            id=str(uuid4()),
            scan_id=scan_id,
            finding_id=finding.id,
            fingerprint=finding.fingerprint,
            rule_id=finding.rule_id,
            path=finding.path,
            title=finding.title,
            severity=finding.severity,
            status="proposed",
            explanation=proposal.explanation,
            impact=proposal.impact,
            patch=proposal.patch,
            manual_steps=list(proposal.manual_steps),
            files=[
                {
                    "path": change.path,
                    "line": change.line,
                    "before": change.before,
                    "after": change.after,
                    "digest": change.digest,
                }
                for change in proposal.changes[:MAX_PATCH_FILES]
            ],
            generated_by="ai" if ai_text is not None else "rule-engine",
        )
        self.session.add(record)
        try:
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            existing = self._for_finding(scan_id, fingerprint)
            raise DuplicateRemediationError(
                "A remediation was already proposed for this finding.",
                details={"remediationId": existing.id if existing is not None else None},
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

    def _for_finding(self, scan_id: str, fingerprint: str) -> Remediation | None:
        return self.session.scalar(
            select(Remediation).where(
                Remediation.scan_id == scan_id, Remediation.fingerprint == fingerprint
            )
        )

    def _clear_finished(self, scan_id: str, fingerprint: str) -> None:
        """Allow a new proposal after an earlier one failed or was rolled back."""
        previous = self._for_finding(scan_id, fingerprint)
        if previous is not None and previous.status in {"failed", "rolled_back"}:
            self.session.delete(previous)
            self.session.flush()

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
        scan = self._scan(record.scan_id)
        changes = self._changes(record)
        if not changes:
            raise RemediationStateError("This remediation has no patch to apply.")

        target = self._source(scan)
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
            record.error = str(
                verification.get("note")
                if not verification["remainingFindings"] and "rescannedFiles" not in verification
                else "Verification failed; the original files were restored."
            )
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
            if record.rule_id == PACKAGE_RULE.id:
                try:
                    remaining.extend(self._vulnerable_at(change, text))
                except VulnerabilityDatabaseError:
                    note = "The vulnerability database could not be reached. Try again later."
                    return {"passed": False, "remainingFindings": [], "note": note}
                continue
            findings = scan_file_sensitivity(change.path)
            findings.extend(scan_for_secrets(change.path, text))
            findings.extend(scan_for_patterns(change.path, text))
            findings.extend(scan_for_confidential(change.path, text))
            # The patch replaces one line. The same problem on other lines is a finding of its own.
            remaining.extend(
                f"{change.path}:{item.line}"
                for item in findings
                if item.rule_id == record.rule_id and item.line == change.line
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

    def _vulnerable_at(self, change: FileChange, text: str) -> list[str]:
        if self.vulnerabilities is None:
            raise VulnerabilityDatabaseError("turned off")
        content = read_packages(change.path, text)
        listed = content.packages if content else ()
        packages = [item for item in listed if item.line == change.line]
        if not packages:
            return [f"{change.path}:{change.line}"]
        return [
            f"{item.path}:{item.line}"
            for item in find_vulnerable_packages(packages, self.vulnerabilities)
        ]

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
        if record is None or record.scan.owner_id != self.owner_id:
            raise RemediationNotFoundError(f"Remediation {remediation_id} was not found.")
        return record

    def history(
        self, limit: int, offset: int, scan_id: str | None = None
    ) -> tuple[list[Remediation], int]:
        count_query = (
            select(func.count())
            .select_from(Remediation)
            .join(Scan, Scan.id == Remediation.scan_id)
            .where(Scan.owner_id == self.owner_id)
        )
        rows_query = (
            select(Remediation)
            .join(Scan, Scan.id == Remediation.scan_id)
            .where(Scan.owner_id == self.owner_id)
        )
        if scan_id:
            count_query = count_query.where(Remediation.scan_id == scan_id)
            rows_query = rows_query.where(Remediation.scan_id == scan_id)
        total = self.session.scalar(count_query) or 0
        rows = self.session.scalars(
            rows_query.options(
                joinedload(Remediation.scan).options(joinedload(Scan.project), defer(Scan.coverage))
            )
            .order_by(Remediation.created_at.desc(), Remediation.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return list(rows), int(total)

    def _locked(self, remediation_id: str) -> Remediation:
        record = self.session.get(Remediation, remediation_id, with_for_update=True)
        if record is None or record.scan.owner_id != self.owner_id:
            raise RemediationNotFoundError(f"Remediation {remediation_id} was not found.")
        return record

    @staticmethod
    def _changes(record: Remediation) -> tuple[FileChange, ...]:
        return tuple(
            FileChange(
                path=str(item["path"]),
                line=int(item["line"]),
                before=str(item["before"]),
                after=str(item["after"]),
                digest=str(item["digest"]),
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
