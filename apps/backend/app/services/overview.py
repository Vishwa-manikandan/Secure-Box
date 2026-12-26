"""Everything the dashboard shows, computed from the user's stored scans."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import ColumnElement, case, func, select
from sqlalchemy.orm import Session, defer, joinedload

from app.core.security import ensure_utc
from app.db.models import Finding, Project, Remediation, Scan, utcnow
from app.schemas.overview import (
    ActivitySlot,
    Overview,
    OverviewActivity,
    OverviewFinding,
    OverviewProject,
    OverviewProjectPage,
)
from app.schemas.remediation import RemediationOut
from app.schemas.scan import ScanSummary
from app.services.projects import list_projects
from app.services.scans import SEVERITIES

ACTIVITY_DAYS = 7
RECENT_SCANS = 5
RECENT_PROJECTS = 5
SLOT_SECONDS = 900
PRIORITY_LIMIT = 5

# How much one open finding lowers a repository's score. A penalty of
# HALF_SCORE_PENALTY halves it, so the score falls quickly at first and never
# hides the difference between bad and worse by sticking at zero.
PENALTY = {"critical": 40, "high": 15, "medium": 5, "low": 1, "info": 0}
HALF_SCORE_PENALTY = 60


def security_score(counts: dict[str, int]) -> int:
    penalty = sum(PENALTY.get(severity, 0) * count for severity, count in counts.items())
    return round(100 * HALF_SCORE_PENALTY / (HALF_SCORE_PENALTY + penalty))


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
        latest = self._latest_completed()
        before = self._latest_completed(Scan.created_at <= week_ago)
        score = _average_score(latest)
        previous = _average_score(before)

        open_counts = dict.fromkeys(SEVERITIES, 0)
        for scan in latest:
            for severity, count in (scan.severity_counts or {}).items():
                open_counts[severity] = open_counts.get(severity, 0) + count

        projects = self.projects(limit=RECENT_PROJECTS, offset=0)
        pending, pending_total = self._pending_fixes()
        recent = self._recent_scans()

        return Overview(
            score=score,
            score_change=score - previous if score is not None and previous is not None else None,
            open_findings=open_counts,
            open_total=sum(open_counts.values()),
            projects_total=projects.total,
            projects=projects.items,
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
                for scan in recent
                if ensure_utc(scan.created_at) >= week_ago
            ],
            activity_slots=self._activity_slots(week_ago),
            latest_scan=ScanSummary.model_validate(recent[0]) if recent else None,
        )

    def projects(self, *, limit: int, offset: int, query: str = "") -> OverviewProjectPage:
        """One page of projects with the result of their newest finished scan."""
        rows, total = list_projects(
            self.session, self.owner_id, limit=limit, offset=offset, query=query
        )
        ids = [project.id for project in rows]
        numbered = (
            select(Project.id, func.row_number().over(order_by=Project.id).label("number"))
            .where(Project.owner_id == self.owner_id)
            .subquery()
        )
        numbers: dict[int, int] = {
            row.id: row.number
            for row in self.session.execute(select(numbered).where(numbered.c.id.in_(ids)))
        }
        scans = {scan.project_id: scan for scan in self._latest_completed(Scan.project_id.in_(ids))}
        items = []
        for project in rows:
            scan = scans.get(project.id)
            items.append(
                OverviewProject(
                    id=project.id,
                    number=numbers[project.id],
                    name=project.name,
                    source_type=project.source_type,
                    score=security_score(scan.severity_counts or {}) if scan else None,
                    findings_count=scan.findings_count if scan else None,
                    severity_counts=(scan.severity_counts or {}) if scan else {},
                    last_scan_id=scan.id if scan else None,
                    last_scan_at=scan.created_at if scan else None,
                )
            )
        return OverviewProjectPage(items=items, total=total)

    def _recent_scans(self) -> list[Scan]:
        return [
            *self.session.scalars(
                select(Scan)
                .where(Scan.owner_id == self.owner_id)
                .options(joinedload(Scan.project), defer(Scan.coverage))
                .order_by(Scan.created_at.desc(), Scan.id.desc())
                .limit(RECENT_SCANS)
            )
        ]

    def _activity_slots(self, since: datetime) -> list[ActivitySlot]:
        slots: dict[int, list[int]] = {}
        for created, status in self.session.execute(
            select(Scan.created_at, Scan.status).where(
                Scan.owner_id == self.owner_id, Scan.created_at >= since
            )
        ):
            slot = slots.setdefault(int(ensure_utc(created).timestamp()) // SLOT_SECONDS, [0, 0])
            slot[0] += 1
            slot[1] += status == "failed"
        return [
            ActivitySlot(
                start=datetime.fromtimestamp(slot * SLOT_SECONDS, UTC), scans=scans, failed=failed
            )
            for slot, (scans, failed) in sorted(slots.items())
        ]

    def _latest_completed(self, *filters: ColumnElement[bool]) -> list[Scan]:
        """The newest finished scan of each project, or of each folder scanned directly."""
        place = (
            func.row_number()
            .over(
                partition_by=(
                    Scan.project_id,
                    case((Scan.project_id.is_(None), Scan.target), else_=None),
                ),
                order_by=(Scan.created_at.desc(), Scan.id.desc()),
            )
            .label("place")
        )
        ranked = (
            select(Scan.id, place)
            .where(Scan.owner_id == self.owner_id, Scan.status == "completed", *filters)
            .subquery()
        )
        return [
            *self.session.scalars(
                select(Scan)
                .join(ranked, ranked.c.id == Scan.id)
                .where(ranked.c.place == 1)
                .options(joinedload(Scan.project), defer(Scan.coverage))
                .order_by(Scan.created_at.desc(), Scan.id.desc())
            )
        ]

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
            .options(
                joinedload(Remediation.scan).options(joinedload(Scan.project), defer(Scan.coverage))
            )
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
