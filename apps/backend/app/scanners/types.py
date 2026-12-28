"""Shared scanner domain types."""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from fnmatch import fnmatch
from pathlib import Path
from typing import Any


class Severity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


SEVERITY_ORDER: dict[Severity, int] = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
    Severity.INFO: 4,
}


@dataclass(frozen=True, slots=True)
class Rule:
    id: str
    title: str
    severity: Severity
    category: str
    description: str
    remediation: str
    cwe: str | None = None
    file_globs: tuple[str, ...] = ()
    # Base confidence in percent for matches from this rule. Detectors may
    # lower or raise it for an individual finding.
    confidence: int = 80

    def applies_to(self, relative_path: str) -> bool:
        if not self.file_globs:
            return True
        name = Path(relative_path).name
        return any(fnmatch(name, glob) or fnmatch(relative_path, glob) for glob in self.file_globs)

    def catalog_entry(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "severity": self.severity.value,
            "category": self.category,
            "description": self.description,
            "remediation": self.remediation,
            "cwe": self.cwe,
            "fileGlobs": list(self.file_globs),
            "confidence": self.confidence,
        }


@dataclass(slots=True)
class FileEntry:
    path: Path
    relative: str
    size: int
    language: str = "text"

    def inventory_entry(self) -> dict[str, Any]:
        return {"path": self.relative, "size": self.size, "language": self.language}


@dataclass(slots=True)
class Finding:
    rule_id: str
    title: str
    severity: Severity
    category: str
    path: str
    line: int
    column: int
    snippet: str
    fingerprint: str
    confidence: int = 80
    end_line: int | None = None
    end_column: int | None = None
    cwe: str | None = None
    remediation: str = ""
    details: dict[str, Any] | None = None

    def sort_key(self) -> tuple[int, str, int, str]:
        return (SEVERITY_ORDER[self.severity], self.path, self.line, self.rule_id)


def clamp_confidence(value: int) -> int:
    return max(0, min(100, int(value)))


def build_finding(
    rule: Rule,
    relative_path: str,
    line: int,
    column: int,
    snippet: str,
    *,
    confidence: int | None = None,
    end_line: int | None = None,
    end_column: int | None = None,
) -> Finding:
    """Create a finding with a stable fingerprint for baselines and dedupe."""
    fingerprint = hashlib.sha256(
        f"{rule.id}|{relative_path}|{line}|{snippet}".encode()
    ).hexdigest()[:16]
    return Finding(
        rule_id=rule.id,
        title=rule.title,
        severity=rule.severity,
        category=rule.category,
        path=relative_path,
        line=line,
        column=column,
        snippet=snippet,
        fingerprint=fingerprint,
        confidence=clamp_confidence(rule.confidence if confidence is None else confidence),
        end_line=end_line,
        end_column=end_column,
        cwe=rule.cwe,
        remediation=rule.remediation,
    )


@dataclass(frozen=True, slots=True)
class ScanOptions:
    max_file_bytes: int = 1_048_576
    max_files: int = 5_000
    max_scan_seconds: float = 120.0
    max_findings: int = 5_000
    max_skipped_entries: int = 200
    max_inventory_entries: int = 5_000


@dataclass(slots=True)
class SkipEntry:
    path: str
    reason: str
    size: int | None = None

    def as_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"path": self.path, "reason": self.reason}
        if self.size is not None:
            payload["size"] = self.size
        return payload


@dataclass(slots=True)
class Coverage:
    """Explicit accounting of what was and was not analysed.

    A skipped file is never silent: every reason is counted and a bounded
    sample is returned to the client. The inventory lists every file the
    scanner considered scannable, so coverage can be audited file by file.
    """

    files_discovered: int = 0
    files_scanned: int = 0
    bytes_scanned: int = 0
    skipped_samples: list[SkipEntry] = field(default_factory=list)
    skipped_counts: dict[str, int] = field(default_factory=dict)
    ignored_directories: list[str] = field(default_factory=list)
    inventory: list[dict[str, Any]] = field(default_factory=list)
    files_by_language: dict[str, int] = field(default_factory=dict)
    inventory_truncated: bool = False
    truncated: bool = False
    notes: list[str] = field(default_factory=list)
    max_skip_samples: int = 200
    max_inventory_entries: int = 5_000

    @property
    def files_skipped(self) -> int:
        return sum(self.skipped_counts.values())

    def record_skip(self, path: str, reason: str, size: int | None = None) -> None:
        self.skipped_counts[reason] = self.skipped_counts.get(reason, 0) + 1
        if len(self.skipped_samples) < self.max_skip_samples:
            self.skipped_samples.append(SkipEntry(path=path, reason=reason, size=size))

    def record_inventory(self, entries: Iterable[FileEntry]) -> None:
        """Persist a deterministic file inventory and a per-language rollup."""
        counts: Counter[str] = Counter()
        stored = 0
        for entry in entries:
            counts[entry.language] += 1
            if stored >= self.max_inventory_entries:
                self.inventory_truncated = True
                continue
            self.inventory.append(entry.inventory_entry())
            stored += 1
        self.files_by_language = dict(sorted(counts.items()))

    def note(self, message: str) -> None:
        if message not in self.notes:
            self.notes.append(message)

    def as_dict(self) -> dict[str, Any]:
        return {
            "files_discovered": self.files_discovered,
            "files_scanned": self.files_scanned,
            "files_skipped": self.files_skipped,
            "bytes_scanned": self.bytes_scanned,
            "skipped": [entry.as_dict() for entry in self.skipped_samples],
            "skipped_counts": dict(sorted(self.skipped_counts.items())),
            "ignored_directories": list(self.ignored_directories),
            "inventory": list(self.inventory),
            "files_by_language": dict(self.files_by_language),
            "inventory_truncated": self.inventory_truncated,
            "truncated": self.truncated,
            "notes": list(self.notes),
        }


@dataclass(slots=True)
class ScanOutcome:
    coverage: Coverage
    findings: list[Finding]
    cancelled: bool = False
