#!/usr/bin/env python3
"""Run a Securebox scan in CI and fail the job on new findings.

The script uses the scanner library directly, so CI needs no running server.
It writes a JSON, Markdown or SARIF report and can compare the result with a
baseline report from the target branch. Only findings that are new compared
with the baseline can fail the job.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime
from fnmatch import fnmatch
from pathlib import Path
from typing import Any
from uuid import uuid4

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.db.models import Finding as FindingModel  # noqa: E402
from app.db.models import Scan as ScanModel  # noqa: E402
from app.scanners import execute_scan  # noqa: E402
from app.scanners.dependencies import OsvClient  # noqa: E402
from app.scanners.types import ScanOptions, Severity  # noqa: E402
from app.services.reports import (  # noqa: E402
    generate_json_report,
    generate_markdown_report,
    generate_sarif_report,
    validate_sarif_structure,
)
from app.services.scans import severity_counts  # noqa: E402

SEVERITY_RANK = {
    "info": 0,
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}
THRESHOLDS = ("none", "info", "low", "medium", "high", "critical")
FORMATS = ("json", "markdown", "sarif")


def build_scan(
    target: Path,
    options: ScanOptions,
    label: str | None,
    *,
    check_packages: bool = True,
) -> tuple[ScanModel, Any]:
    started = datetime.now(UTC)
    lookup = OsvClient("https://api.osv.dev") if check_packages else None
    try:
        outcome = execute_scan(target, options, vulnerabilities=lookup)
    finally:
        if lookup is not None:
            lookup.close()
    completed = datetime.now(UTC)
    coverage = outcome.coverage
    scan = ScanModel(
        id=f"ci-{uuid4().hex[:12]}",
        label=label,
        target=str(target),
        target_name=target.name or str(target),
        status="cancelled" if outcome.cancelled else "completed",
        created_at=started,
        queued_at=started,
        started_at=started,
        completed_at=completed,
        cancelled_at=completed if outcome.cancelled else None,
        duration_ms=int((completed - started).total_seconds() * 1000),
        files_discovered=coverage.files_discovered,
        files_scanned=coverage.files_scanned,
        files_skipped=coverage.files_skipped,
        coverage=coverage.as_dict(),
    )
    scan.findings = [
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
        )
        for finding in outcome.findings
    ]
    scan.findings_count = len(scan.findings)
    counts = dict.fromkeys((severity.value for severity in Severity), 0)
    for finding in scan.findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1
    scan.severity_counts = counts
    return scan, outcome


def load_baseline_fingerprints(path: Path) -> set[str]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SystemExit(f"error: cannot read baseline {path}: {exc}") from exc

    fingerprints: set[str] = set()
    if isinstance(document, dict) and isinstance(document.get("findings"), list):
        for finding in document["findings"]:
            if isinstance(finding, dict) and isinstance(finding.get("fingerprint"), str):
                fingerprints.add(finding["fingerprint"])
        return fingerprints
    runs = document.get("runs") if isinstance(document, dict) else None
    if isinstance(runs, list):
        for run in runs:
            for result in (run or {}).get("results") or []:
                partial = (result or {}).get("partialFingerprints") or {}
                value = partial.get("securebox/v1")
                if isinstance(value, str) and value:
                    fingerprints.add(value)
        return fingerprints
    raise SystemExit(f"error: baseline {path} is not a Securebox JSON or SARIF report")


def leave_out(scan: ScanModel, patterns: Sequence[str]) -> int:
    """Drop findings in the given paths from the report. Returns how many."""
    kept = [
        finding
        for finding in scan.findings
        if not any(fnmatch(finding.path, pattern) for pattern in patterns)
    ]
    removed = len(scan.findings) - len(kept)
    scan.findings = kept
    scan.findings_count = len(kept)
    scan.severity_counts = severity_counts(kept)
    return removed


def blocking_findings(
    scan: ScanModel,
    *,
    threshold: str,
    baseline: set[str] | None,
) -> list[FindingModel]:
    if threshold == "none":
        return []
    minimum = SEVERITY_RANK[threshold]
    blocking: list[FindingModel] = []
    for finding in scan.findings:
        if SEVERITY_RANK.get(finding.severity, 0) < minimum:
            continue
        if baseline is not None and finding.fingerprint in baseline:
            continue
        blocking.append(finding)
    return blocking


def render(scan: ScanModel, fmt: str, comparison: dict[str, Any] | None) -> str:
    if fmt == "json":
        return json.dumps(generate_json_report(scan, comparison), indent=2, ensure_ascii=False)
    if fmt == "markdown":
        return generate_markdown_report(scan, comparison)
    document = generate_sarif_report(scan, comparison)
    problems = validate_sarif_structure(document)
    if problems:
        raise SystemExit(f"error: generated SARIF is invalid: {problems[0]}")
    return json.dumps(document, indent=2, ensure_ascii=False)


def summary_markdown(
    scan: ScanModel,
    blocking: list[FindingModel],
    *,
    threshold: str,
    baseline: set[str] | None,
    left_out: int = 0,
) -> str:
    counts = scan.severity_counts or {}
    lines = [
        "## Securebox scan",
        "",
        f"- **Target:** `{scan.target}`",
        f"- **Status:** {scan.status}",
        f"- **Files analyzed:** {scan.files_scanned} of {scan.files_discovered}",
        f"- **Findings:** {scan.findings_count}",
        f"- **Fail threshold:** {threshold}",
        f"- **Baseline:** {'yes' if baseline is not None else 'no'}",
        f"- **Left out by --allow:** {left_out}",
        "",
        "| Severity | Count |",
        "|---|---:|",
    ]
    for severity in ("critical", "high", "medium", "low", "info"):
        lines.append(f"| {severity} | {counts.get(severity, 0)} |")
    lines.append("")
    if blocking:
        lines.append(f"### {len(blocking)} new finding(s) at or above `{threshold}`")
        lines.append("")
        for finding in blocking[:25]:
            lines.append(
                f"- `{finding.severity}` **{finding.title}** ({finding.rule_id}) "
                f"at `{finding.path}:{finding.line}`"
            )
        if len(blocking) > 25:
            lines.append(f"- …and {len(blocking) - 25} more")
    elif threshold == "none":
        lines.append("Policy failures are disabled for this run.")
    else:
        lines.append(f"No new findings at or above `{threshold}`.")
    lines.append("")
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Scan a repository and fail on new findings.")
    parser.add_argument("--path", default=".", help="File or directory to scan.")
    parser.add_argument("--format", choices=FORMATS, default="sarif")
    parser.add_argument("--output", default="-", help="Report path, or - for stdout.")
    parser.add_argument("--fail-on", choices=THRESHOLDS, default="high")
    parser.add_argument(
        "--baseline",
        default=None,
        help="Earlier JSON or SARIF report. Only findings missing from it can fail the job.",
    )
    parser.add_argument(
        "--allow",
        action="append",
        default=[],
        metavar="GLOB",
        help="Leave findings in these paths out of the report and count them. Repeatable.",
    )
    parser.add_argument(
        "--no-package-check",
        action="store_true",
        help="Do not look up package names and versions in the public OSV database.",
    )
    parser.add_argument("--summary", default=None, help="Append a Markdown summary to this file.")
    parser.add_argument("--label", default="CI scan")
    parser.add_argument(
        "--max-files", type=int, default=20_000, help="Maximum number of files to analyze."
    )
    parser.add_argument(
        "--max-file-bytes", type=int, default=1_048_576, help="Maximum size of one file."
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    target = Path(args.path).expanduser().resolve()
    if not target.exists():
        print(f"error: target does not exist: {target}", file=sys.stderr)
        return 2
    baseline: set[str] | None = None
    if args.baseline:
        baseline = load_baseline_fingerprints(Path(args.baseline))

    options = ScanOptions(max_files=args.max_files, max_file_bytes=args.max_file_bytes)
    try:
        scan, _outcome = build_scan(
            target, options, args.label, check_packages=not args.no_package_check
        )
    except Exception as exc:  # The CLI reports the failure and exits.
        print(f"error: scan failed: {exc}", file=sys.stderr)
        return 2

    left_out = leave_out(scan, args.allow)
    body = render(scan, args.format, None)

    if args.output == "-":
        print(body)
    else:
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(body + ("\n" if not body.endswith("\n") else ""), encoding="utf-8")

    blocking = blocking_findings(scan, threshold=args.fail_on, baseline=baseline)
    summary = summary_markdown(
        scan, blocking, threshold=args.fail_on, baseline=baseline, left_out=left_out
    )
    if args.summary:
        summary_path = Path(args.summary)
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        with summary_path.open("a", encoding="utf-8") as handle:
            handle.write(summary)
    print(summary, file=sys.stderr)

    if args.fail_on == "none":
        return 0
    return 1 if blocking else 0


if __name__ == "__main__":
    raise SystemExit(main())
