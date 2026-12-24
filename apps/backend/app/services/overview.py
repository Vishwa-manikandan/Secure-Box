"""Everything the dashboard shows, computed from the user's stored scans."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session, defer, lazyload

from app.core.security import ensure_utc
from app.db.models import Finding, Project, Remediation, Scan, utcnow
from app.schemas.overview import (
    Overview,
    OverviewActivity,
    OverviewFinding,
    OverviewProject,
)
from app.schemas.remediation import RemediationOut
from app.schemas.scan import ScanSummary
from app.services.scans import SEVERITIES

ACTIVITY_DAYS = 7
MAX_SCANS = 1_000
PRIORITY_LIMIT = 5

# How much one open finding lowers a repository's score. A penalty of
# HALF_SCORE_PENALTY halves it, so the score falls quickly at first and never
# hides the difference between bad and worse by sticking at zero.
PENALTY = {"critical": 40, "high": 15, "medium": 5, "low": 1, "info": 0}
HALF_SCORE_PENALTY = 60


def security_score(counts: dict[str, int]) -> int:
    penalty = sum(PENALTY.get(severity, 0) * count for severity, count in counts.items())
    return round(100 * HALF_SCORE_PENALTY / (HALF_SCORE_PENALTY + penalty))


def _group_key(scan: Scan) -> tuple[str, str]:
    if scan.project_id is not None:
        return ("project", str(scan.project_id))
    return ("local", scan.target)


def _average_score(scans: list[Scan]) -> int | None:
    if not scans:
        return None
    return round(sum(security_score(scan.severity_counts or {}) for scan in scans) / len(scans))


class OverviewService:
    def __init__(self, session: Session, *, owner_id: int) -> None:
        self.session = session
        self.owner_id = owner_id

    def build(self) -> Overview:
        now = utcnow()
        week_ago = now - timedelta(days=ACTIVITY_DAYS)
        completed = self._scans(Scan.status == "completed", limit=MAX_SCANS)
        latest = self._latest_per_group(completed)
        before = self._latest_per_group(
            [scan for scan in completed if ensure_utc(scan.created_at) <= week_ago]
        )
        score = _average_score(latest)
        previous = _average_score(before)

        open_counts = dict.fromkeys(SEVERITIES, 0)
        for scan in latest:
            for severity, count in (scan.severity_counts or {}).items():
                open_counts[severity] = open_counts.get(severity, 0) + count

        projects = self.session.scalars(
            select(Project)
            .where(Project.owner_id == self.owner_id)
            .order_by(Project.updated_at.desc(), Project.id.desc())
        ).all()
        pending, pending_total = self._pending_fixes()
        recent = self._scans(limit=1)

        return Overview(
            score=score,
            score_change=score - previous if score is not None and previous is not None else None,
            open_findings=open_counts,
            open_total=sum(open_counts.values()),
            projects_total=len(projects),
            projects=self._projects([*projects], latest),
            pending_fixes=pending,
            pending_fixes_total=pending_total,
            priorities=self._priorities(latest),
            activity=[
                OverviewActivity(
                    id=scan.id,
                    label=scan.label or scan.target_name,
                    status=scan.status,
                    created_at=scan.created_at,
                    findings_count=scan.findings_count,
                )
                for scan in self._scans(Scan.created_at >= week_ago, limit=100)
            ],
            latest_scan=ScanSummary.model_validate(recent[0]) if recent else None,
        )

    def _scans(self, *filters: ColumnElement[bool], limit: int) -> list[Scan]:
        query = select(Scan).where(Scan.owner_id == self.owner_id)
        for condition in filters:
            query = query.where(condition)
        return [
            *self.session.scalars(
                query.options(lazyload(Scan.findings), defer(Scan.coverage))
                .order_by(Scan.created_at.desc(), Scan.id.desc())
                .limit(limit)
            )
        ]

    @staticmethod
    def _latest_per_group(newest_first: list[Scan]) -> list[Scan]:
        groups: dict[tuple[str, str], Scan] = {}
        for scan in newest_first:
            groups.setdefault(_group_key(scan), scan)
        return [*groups.values()]

    def _pending_fixes(self) -> tuple[list[RemediationOut], int]:
        condition = (
            Scan.owner_id == self.owner_id,
            Remediation.status == "proposed",
            Remediation.patch.is_not(None),
        )
        total = self.session.scalar(
            select(func.count())
            .select_from(Remediation)
            .join(Scan, Scan.id == Remediation.scan_id)
            .where(*condition)
        )
        rows = self.session.scalars(
            select(Remediation)
            .join(Scan, Scan.id == Remediation.scan_id)
            .where(*condition)
            .order_by(Remediation.created_at.desc())
            .limit(2)
        ).all()
        return [RemediationOut.from_record(row) for row in rows], int(total or 0)

    def _priorities(self, latest: list[Scan]) -> list[OverviewFinding]:
        """The most severe open findings, with the state of any fix for them."""
        scans = {scan.id: scan for scan in latest}
        items: list[OverviewFinding] = []
        for severity in SEVERITIES:
            room = PRIORITY_LIMIT - len(items)
            if room <= 0 or not scans:
                break
            rows = self.session.execute(
                select(Finding, Remediation)
                .outerjoin(
                    Remediation,
                    (Remediation.scan_id == Finding.scan_id)
                    & (Remediation.fingerprint == Finding.fingerprint),
                )
                .where(Finding.scan_id.in_(scans), Finding.severity == severity)
                .order_by(Finding.confidence.desc(), Finding.id)
                .limit(room)
            ).all()
            for finding, remediation in rows:
                items.append(
                    OverviewFinding(
                        scan_id=finding.scan_id,
                        fingerprint=finding.fingerprint,
                        title=finding.title,
                        severity=finding.severity,
                        path=finding.path,
                        line=finding.line,
                        project_name=scans[finding.scan_id].display_target,
                        fix_id=remediation.id if remediation is not None else None,
                        fix_status=remediation.status if remediation is not None else None,
                    )
                )
        return items

    @staticmethod
    def _projects(projects: list[Project], latest: list[Scan]) -> list[OverviewProject]:
        by_project = {scan.project_id: scan for scan in latest if scan.project_id is not None}
        result = []
        for project in projects:
            scan = by_project.get(project.id)
            result.append(
                OverviewProject(
                    id=project.id,
                    name=project.name,
                    source_type=project.source_type,
                    score=security_score(scan.severity_counts or {}) if scan else None,
                    findings_count=scan.findings_count if scan else None,
                    severity_counts=(scan.severity_counts or {}) if scan else {},
                    last_scan_id=scan.id if scan else None,
                    last_scan_at=scan.created_at if scan else None,
                )
            )
        return result
