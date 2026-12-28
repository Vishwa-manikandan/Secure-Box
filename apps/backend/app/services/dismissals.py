"""Findings that a person marked as no problem.

The decision belongs to the project. It changes every stored scan of the
project, so counts, scores, reports and comparisons agree with each other, and
later scans apply it again.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable

from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, defer

from app.core.errors import FindingNotDismissibleError, RemediationFindingNotFoundError
from app.db.models import Finding, FindingDismissal, Remediation, Scan, ScanComparison
from app.services.scans import SEVERITIES, ScanService

_WHITESPACE = re.compile(r"\s+")


def finding_identity(finding: Finding) -> str:
    """Identify a finding without its line, so moving code keeps the decision.

    Secrets are the exception. Their snippet is masked, so a new secret can look
    like the old one; it must never inherit the decision. A package with a new
    advisory is a new problem as well.
    """
    parts = [finding.rule_id, finding.path, _WHITESPACE.sub(" ", (finding.snippet or "").strip())]
    if finding.category in {"secret", "confidential_data"}:
        parts.append(finding.fingerprint)
    if finding.details:
        parts += sorted(str(item["id"]) for item in finding.details.get("advisories", []))
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:32]


def apply_dismissals(session: Session, project_id: int | None, findings: Iterable[Finding]) -> None:
    """Mark findings of a new scan that a person dismissed before."""
    if project_id is None:
        return
    known = set(
        session.scalars(
            select(FindingDismissal.identity).where(FindingDismissal.project_id == project_id)
        )
    )
    if known:
        for finding in findings:
            finding.dismissed = finding_identity(finding) in known


class DismissalService:
    def __init__(self, session: Session, scans: ScanService) -> None:
        self.session = session
        self.scans = scans

    def dismiss(self, scan_id: str, fingerprint: str, reason: str) -> Scan:
        scan, project_id, identity, matches = self._find(scan_id, fingerprint)
        self.session.add(FindingDismissal(project_id=project_id, identity=identity, reason=reason))
        try:
            self.session.flush()
        except IntegrityError:
            # Already dismissed, for example in another tab.
            self.session.rollback()
            return self.scans.get(scan_id)
        self._mark(matches, True)
        # A fix that nobody approved yet has no purpose any more.
        for finding in matches:
            self.session.execute(
                delete(Remediation).where(
                    Remediation.scan_id == finding.scan_id,
                    Remediation.fingerprint == finding.fingerprint,
                    Remediation.status == "proposed",
                )
            )
        self.session.commit()
        return scan

    def restore(self, scan_id: str, fingerprint: str) -> Scan:
        scan, project_id, identity, matches = self._find(scan_id, fingerprint)
        self.session.execute(
            delete(FindingDismissal).where(
                FindingDismissal.project_id == project_id, FindingDismissal.identity == identity
            )
        )
        self._mark(matches, False)
        self.session.commit()
        return scan

    def _find(self, scan_id: str, fingerprint: str) -> tuple[Scan, int, str, list[Finding]]:
        scan = self.scans.get(scan_id)
        finding = self.session.scalar(
            select(Finding).where(Finding.scan_id == scan.id, Finding.fingerprint == fingerprint)
        )
        if finding is None:
            raise RemediationFindingNotFoundError("This finding was not found.")
        if scan.project_id is None:
            raise FindingNotDismissibleError("Only findings of a project can be ignored.")
        identity = finding_identity(finding)
        candidates = self.session.scalars(
            select(Finding)
            .join(Scan, Scan.id == Finding.scan_id)
            .where(
                Scan.project_id == scan.project_id,
                Finding.rule_id == finding.rule_id,
                Finding.path == finding.path,
            )
        )
        matches = [item for item in candidates if finding_identity(item) == identity]
        return scan, scan.project_id, identity, matches

    def _mark(self, findings: list[Finding], dismissed: bool) -> None:
        for finding in findings:
            finding.dismissed = dismissed
        self.session.flush()
        affected = {finding.scan_id for finding in findings}
        for scan in self.session.scalars(
            select(Scan).where(Scan.id.in_(affected)).options(defer(Scan.coverage))
        ):
            counts = dict.fromkeys(SEVERITIES, 0)
            hidden = 0
            for severity, is_dismissed, count in self.session.execute(
                select(Finding.severity, Finding.dismissed, func.count())
                .where(Finding.scan_id == scan.id)
                .group_by(Finding.severity, Finding.dismissed)
            ):
                if is_dismissed:
                    hidden += count
                else:
                    counts[severity] = count
            scan.severity_counts = counts
            scan.findings_count = sum(counts.values())
            scan.dismissed_count = hidden
        # Stored comparisons are derived. They are made again when needed.
        self.session.execute(
            delete(ScanComparison).where(
                or_(
                    ScanComparison.base_scan_id.in_(affected),
                    ScanComparison.head_scan_id.in_(affected),
                )
            )
        )
