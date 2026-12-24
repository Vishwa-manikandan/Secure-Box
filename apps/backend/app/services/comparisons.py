"""Compare two scans and track fixed, reopened and newly introduced findings.

A finding is matched by fingerprint first. If the fingerprint changed because a
line moved, a looser identity of rule, path and normalized snippet is used. A
finding that is absent in the baseline but present in an earlier scan of the
same project is reported as reopened, not new.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import (
    ComparisonUnavailableError,
    NoBaselineScanError,
    ScanNotFoundError,
)
from app.core.logging import redact_text
from app.db.models import Finding, Scan
from app.db.models import ScanComparison as ScanComparisonModel

COMPARISON_STATUSES = ("completed", "partial")
MAX_LISTED_FINDINGS = 200
REOPEN_LOOKBACK = 20

_WHITESPACE = re.compile(r"\s+")


def _clean(value: Any) -> Any:
    return redact_text(value) if isinstance(value, str) else value


def _normalized_snippet(snippet: str | None) -> str:
    return _WHITESPACE.sub(" ", (snippet or "").strip())


def _loose_identity(finding: Finding) -> str:
    raw = f"{finding.rule_id}|{finding.path}|{_normalized_snippet(finding.snippet)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _finding_payload(finding: Finding) -> dict[str, Any]:
    return {
        "rule_id": _clean(finding.rule_id),
        "title": _clean(finding.title),
        "severity": _clean(finding.severity),
        "category": _clean(finding.category),
        "cwe": _clean(finding.cwe),
        "path": _clean(finding.path),
        "line": finding.line,
        "column": finding.column,
        "end_line": finding.end_line,
        "end_column": finding.end_column,
        "confidence": finding.confidence,
        "fingerprint": _clean(finding.fingerprint),
        "snippet": _clean(finding.snippet),
        "remediation": _clean(finding.remediation),
    }


def _scan_summary(scan: Scan) -> dict[str, Any]:
    return {
        "scan_id": scan.id,
        "label": _clean(scan.label),
        "target": _clean(scan.display_target),
        "target_name": _clean(scan.target_name),
        "project_id": scan.project_id,
        "status": scan.status,
        "created_at": _iso(scan.created_at),
        "completed_at": _iso(scan.completed_at),
        "findings_count": scan.findings_count,
        "severity_counts": dict(scan.severity_counts or {}),
    }


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


class ComparisonService:
    def __init__(self, session: Session, *, owner_id: int) -> None:
        self.session = session
        self.owner_id = owner_id

    def compare(
        self,
        head_scan_id: str,
        base_scan_id: str | None = None,
        *,
        persist: bool = True,
    ) -> dict[str, Any]:
        head = self._get_scan(head_scan_id)
        base = self._get_scan(base_scan_id) if base_scan_id else self.baseline_for(head)
        if base.id == head.id:
            raise ComparisonUnavailableError("A scan cannot be compared with itself.")
        self._check_comparable(base, head)

        payload = self._build_payload(base, head)
        if persist:
            self._store(base, head, payload)
        return payload

    def baseline_for(self, head: Scan) -> Scan:
        """Return the previous completed scan of the same project or target."""
        query = select(Scan).where(
            Scan.owner_id == self.owner_id,
            Scan.id != head.id,
            Scan.status.in_(COMPARISON_STATUSES),
            Scan.created_at <= head.created_at,
        )
        if head.project_id is not None:
            query = query.where(Scan.project_id == head.project_id)
        else:
            query = query.where(Scan.project_id.is_(None), Scan.target == head.target)
        query = query.order_by(Scan.created_at.desc(), Scan.id.desc()).limit(1)
        baseline = self.session.scalar(query)
        if baseline is None:
            raise NoBaselineScanError(
                "No earlier completed scan exists for this project or target.",
                details={"scanId": head.id, "projectId": head.project_id},
            )
        return baseline

    def _get_scan(self, scan_id: str) -> Scan:
        scan = self.session.get(Scan, scan_id)
        if scan is None or scan.owner_id != self.owner_id:
            raise ScanNotFoundError(f"Scan {scan_id} was not found.")
        return scan

    def _check_comparable(self, base: Scan, head: Scan) -> None:
        for scan in (base, head):
            if scan.status not in COMPARISON_STATUSES:
                raise ComparisonUnavailableError(
                    "Only completed scans can be compared.",
                    details={"scanId": scan.id, "status": scan.status},
                )
        same_project = base.project_id is not None and base.project_id == head.project_id
        same_target = base.project_id is None and base.target == head.target
        if not (same_project or same_target):
            raise ComparisonUnavailableError(
                "The scans belong to different projects or targets.",
                details={
                    "baseProjectId": base.project_id,
                    "headProjectId": head.project_id,
                },
            )

    def _build_payload(self, base: Scan, head: Scan) -> dict[str, Any]:
        base_findings = list(base.findings or [])
        head_findings = list(head.findings or [])

        head_by_fingerprint: dict[str, list[int]] = defaultdict(list)
        for index, finding in enumerate(head_findings):
            head_by_fingerprint[finding.fingerprint].append(index)
        matched_head: set[int] = set()
        unchanged: list[dict[str, Any]] = []
        unmatched_base: list[Finding] = []

        for finding in base_findings:
            candidates = head_by_fingerprint.get(finding.fingerprint)
            if candidates:
                index = candidates.pop(0)
                matched_head.add(index)
                unchanged.append(_finding_payload(head_findings[index]))
            else:
                unmatched_base.append(finding)

        head_by_loose: dict[str, list[int]] = defaultdict(list)
        for index, finding in enumerate(head_findings):
            if index not in matched_head:
                head_by_loose[_loose_identity(finding)].append(index)

        fixed: list[dict[str, Any]] = []
        for finding in unmatched_base:
            candidates = head_by_loose.get(_loose_identity(finding))
            if candidates:
                index = candidates.pop(0)
                matched_head.add(index)
                unchanged.append(_finding_payload(head_findings[index]))
            else:
                fixed.append(_finding_payload(finding))

        newly_seen = [
            finding for index, finding in enumerate(head_findings) if index not in matched_head
        ]
        earlier = self._earlier_loose_identities(base)
        new: list[dict[str, Any]] = []
        reopened: list[dict[str, Any]] = []
        for finding in newly_seen:
            payload = _finding_payload(finding)
            previous_scan_id = earlier.get(_loose_identity(finding))
            if previous_scan_id is not None:
                payload["previously_seen_in"] = previous_scan_id
                reopened.append(payload)
            else:
                new.append(payload)

        counts = {
            "new": len(new),
            "fixed": len(fixed),
            "reopened": len(reopened),
            "unchanged": len(unchanged),
            "net_change": len(head_findings) - len(base_findings),
        }
        changed_total = len(new) + len(fixed) + len(reopened)
        return {
            "base": _scan_summary(base),
            "head": _scan_summary(head),
            "counts": counts,
            "new": new[:MAX_LISTED_FINDINGS],
            "fixed": fixed[:MAX_LISTED_FINDINGS],
            "reopened": reopened[:MAX_LISTED_FINDINGS],
            "unchanged": unchanged[:MAX_LISTED_FINDINGS],
            "truncated": (
                changed_total > MAX_LISTED_FINDINGS or len(unchanged) > MAX_LISTED_FINDINGS
            ),
            "generated_at": _iso(head.completed_at or head.created_at),
        }

    def _earlier_loose_identities(self, base: Scan) -> dict[str, str]:
        """Map loose finding identities in earlier scans to their scan id."""
        query = select(Scan).where(
            Scan.owner_id == self.owner_id,
            Scan.id != base.id,
            Scan.status.in_(COMPARISON_STATUSES),
            Scan.created_at <= base.created_at,
        )
        if base.project_id is not None:
            query = query.where(Scan.project_id == base.project_id)
        else:
            query = query.where(Scan.project_id.is_(None), Scan.target == base.target)
        query = query.order_by(Scan.created_at.desc(), Scan.id.desc()).limit(REOPEN_LOOKBACK)

        seen: dict[str, str] = {}
        for scan in self.session.scalars(query).all():
            for finding in scan.findings or []:
                seen.setdefault(_loose_identity(finding), scan.id)
        return seen

    def _store(self, base: Scan, head: Scan, payload: dict[str, Any]) -> None:
        existing = self.session.scalar(
            select(ScanComparisonModel).where(
                ScanComparisonModel.base_scan_id == base.id,
                ScanComparisonModel.head_scan_id == head.id,
            )
        )
        if existing is None:
            existing = ScanComparisonModel(
                base_scan_id=base.id,
                head_scan_id=head.id,
                counts={},
                payload={},
            )
            self.session.add(existing)
        existing.counts = dict(payload["counts"])
        existing.payload = payload
        try:
            self.session.commit()
        except IntegrityError:
            # The same page opened twice at once: the other request stored the
            # same comparison first.
            self.session.rollback()
