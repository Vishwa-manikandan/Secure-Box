"""LangGraph orchestration for a repository scan.

It discovers files, runs every analyzer over each file exactly once, looks up the
packages in the vulnerability database, then finalises the report. The package
lookup is the only step that uses the network, and no step uses a model.

Cancellation is cooperative: the worker checks ``should_cancel`` between files
and returns the findings collected so far.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.scanners.confidential import scan_file_sensitivity, scan_for_confidential
from app.scanners.dependencies import (
    VulnerabilityDatabaseError,
    VulnerabilityLookup,
    find_vulnerable_packages,
)
from app.scanners.discovery import discover_files
from app.scanners.packages import PackageFile, read_packages, without_locked_manifests
from app.scanners.patterns import scan_for_patterns
from app.scanners.secrets import scan_for_secrets
from app.scanners.types import Coverage, FileEntry, Finding, ScanOptions, ScanOutcome

logger = logging.getLogger(__name__)

MAX_FINDINGS_PER_FILE = 200
PROGRESS_INTERVAL = 10


class ScanState(TypedDict, total=False):
    root: Path
    options: ScanOptions
    deadline: float
    coverage: Coverage
    files: list[FileEntry]
    findings: list[Finding]
    package_files: list[tuple[str, PackageFile]]
    vulnerabilities: VulnerabilityLookup | None
    notes: list[str]
    cancelled: bool
    should_cancel: Callable[[], bool] | None
    on_progress: Callable[[int, int], None] | None


def _discover(state: ScanState) -> dict[str, object]:
    options = state["options"]
    coverage = state["coverage"]
    entries, discovered = discover_files(
        state["root"],
        max_file_bytes=options.max_file_bytes,
        max_files=options.max_files,
        max_skip_samples=options.max_skipped_entries,
    )
    coverage.files_discovered = discovered.files_discovered
    coverage.skipped_samples = discovered.skipped_samples
    coverage.skipped_counts = discovered.skipped_counts
    coverage.ignored_directories = discovered.ignored_directories
    coverage.truncated = discovered.truncated
    for note in discovered.notes:
        coverage.note(note)
    coverage.max_inventory_entries = options.max_inventory_entries
    coverage.record_inventory(entries)
    if coverage.inventory_truncated:
        coverage.note(
            f"File inventory limited to {options.max_inventory_entries} entries; "
            "counts still cover every discovered file."
        )

    on_progress = state.get("on_progress")
    if on_progress is not None:
        on_progress(0, len(entries))

    logger.info(
        "scan.discover",
        extra={
            "context": {
                "files": len(entries),
                "skipped": coverage.files_skipped,
            }
        },
    )
    return {"files": entries, "coverage": coverage}


def _analyze(state: ScanState) -> dict[str, object]:
    coverage = state["coverage"]
    findings: list[Finding] = []
    notes: list[str] = []
    package_files: list[tuple[str, PackageFile]] = []
    files = state["files"]
    should_cancel = state.get("should_cancel")
    on_progress = state.get("on_progress")
    cancelled = False

    for index, entry in enumerate(files):
        if should_cancel is not None and should_cancel():
            cancelled = True
            remaining = len(files) - index
            coverage.skipped_counts["cancelled"] = (
                coverage.skipped_counts.get("cancelled", 0) + remaining
            )
            coverage.truncated = True
            coverage.note("Scan was cancelled; results cover only the files already read.")
            break
        if time.monotonic() > state["deadline"]:
            remaining = len(files) - index
            coverage.skipped_counts["not_analyzed_budget"] = (
                coverage.skipped_counts.get("not_analyzed_budget", 0) + remaining
            )
            coverage.truncated = True
            coverage.note("Scan time budget exhausted; remaining files were not analysed.")
            break
        try:
            data = entry.path.read_bytes()
        except OSError:
            coverage.record_skip(entry.relative, "unreadable", entry.size)
            continue

        text = data.decode("utf-8", errors="replace")
        coverage.files_scanned += 1
        coverage.bytes_scanned += entry.size

        packages = read_packages(entry.relative, text)
        if packages is not None:
            package_files.append((entry.relative, packages))
        if entry.size > state["options"].max_file_bytes:
            # Only lockfiles may be this large. Their packages are all that matters.
            notes.append(f"{entry.relative} is large, so only its packages were checked.")
            continue

        file_findings = scan_file_sensitivity(entry.relative)
        file_findings.extend(scan_for_secrets(entry.relative, text))
        file_findings.extend(scan_for_patterns(entry.relative, text))
        file_findings.extend(scan_for_confidential(entry.relative, text))
        if len(file_findings) > MAX_FINDINGS_PER_FILE:
            notes.append(f"{entry.relative}: findings truncated to {MAX_FINDINGS_PER_FILE}.")
            file_findings = file_findings[:MAX_FINDINGS_PER_FILE]
        findings.extend(file_findings)

        if on_progress is not None:
            processed = index + 1
            if processed % PROGRESS_INTERVAL == 0 or processed == len(files):
                on_progress(processed, len(files))

    if coverage.files_scanned == 0 and not cancelled:
        coverage.note("No readable text files were analysed.")

    return {
        "findings": findings,
        "notes": notes,
        "cancelled": cancelled,
        "package_files": package_files,
    }


def _check_packages(state: ScanState) -> dict[str, object]:
    """Look up every package version. Says so when that was not possible."""
    notes = state["notes"]
    package_files = state["package_files"]
    if state.get("cancelled") or not package_files:
        return {}
    for path, content in package_files:
        if content.unpinned < 0:
            notes.append(f"{path} could not be read as a package list, so it was not checked.")
    used = without_locked_manifests(package_files)
    packages = [package for content in used for package in content.packages]
    unpinned = sum(max(0, content.unpinned) for content in used)
    if unpinned:
        notes.append(
            f"{unpinned} package entries name no exact version, so they were not checked. "
            "Add a lockfile to check them."
        )
    lookup = state.get("vulnerabilities")
    if not packages:
        return {"notes": notes}
    if lookup is None:
        notes.append(f"{len(packages)} packages were not checked: the package check is turned off.")
        return {"notes": notes}
    try:
        found = find_vulnerable_packages(packages, lookup)
    except VulnerabilityDatabaseError as exc:
        logger.warning("scan.packages_unavailable", extra={"context": {"reason": str(exc)}})
        notes.append(
            f"{len(packages)} packages were not checked: the vulnerability database could not "
            "be reached. Scan again later."
        )
        return {"notes": notes}
    count = len(packages)
    what = "1 package was" if count == 1 else f"{count:,} packages were"
    notes.append(f"{what} checked against the OSV vulnerability database.")
    return {"findings": [*state["findings"], *found], "notes": notes}


def _finalize(state: ScanState) -> dict[str, object]:
    options = state["options"]
    coverage = state["coverage"]
    findings = state["findings"]

    deduped: dict[tuple[str, str, int, int, str], Finding] = {}
    for finding in findings:
        key = (finding.rule_id, finding.path, finding.line, finding.column, finding.fingerprint)
        deduped.setdefault(key, finding)
    ordered = sorted(deduped.values(), key=Finding.sort_key)

    if len(ordered) > options.max_findings:
        coverage.truncated = True
        coverage.note(
            f"Finding limit of {options.max_findings} reached; additional findings were dropped."
        )
        ordered = ordered[: options.max_findings]

    logger.info(
        "scan.complete",
        extra={
            "context": {
                "files_scanned": coverage.files_scanned,
                "files_skipped": coverage.files_skipped,
                "findings": len(ordered),
                "cancelled": bool(state.get("cancelled")),
            }
        },
    )
    return {"findings": ordered}


def build_scan_graph() -> Any:
    graph = StateGraph(ScanState)
    graph.add_node("discover", _discover)
    graph.add_node("analyze", _analyze)
    graph.add_node("packages", _check_packages)
    graph.add_node("finalize", _finalize)
    graph.add_edge(START, "discover")
    graph.add_edge("discover", "analyze")
    graph.add_edge("analyze", "packages")
    graph.add_edge("packages", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile()


_SCAN_GRAPH = build_scan_graph()


def execute_scan(
    root: Path,
    options: ScanOptions,
    *,
    vulnerabilities: VulnerabilityLookup | None = None,
    should_cancel: Callable[[], bool] | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> ScanOutcome:
    initial: ScanState = {
        "root": root,
        "options": options,
        "deadline": time.monotonic() + options.max_scan_seconds,
        "findings": [],
        "notes": [],
        "package_files": [],
        "vulnerabilities": vulnerabilities,
        "coverage": Coverage(),
        "cancelled": False,
        "should_cancel": should_cancel,
        "on_progress": on_progress,
    }
    result = _SCAN_GRAPH.invoke(initial)
    coverage: Coverage = result["coverage"]
    for note in result.get("notes", []):
        coverage.note(note)
    return ScanOutcome(
        coverage=coverage,
        findings=list(result["findings"]),
        cancelled=bool(result.get("cancelled")),
    )
