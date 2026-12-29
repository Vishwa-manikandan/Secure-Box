"""Report generation from persisted Scan/Finding records.

All serialized fields that may contain sensitive data are sanitized before
output. Evidence is never trusted from storage without re-sanitization.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from datetime import datetime
from typing import Any
from urllib.parse import quote

from app.core.logging import redact_text
from app.db.models import Finding, Scan
from app.scanners.dependencies import PACKAGE_RULE

SARIF_VERSION = "2.1.0"
SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
SUPPORTED_FORMATS = ("json", "markdown", "sarif", "md")

LEVELS = {
    "critical": "error",
    "high": "error",
    "medium": "warning",
    "low": "note",
    "info": "note",
}

SEVERITY_ORDER = ("critical", "high", "medium", "low", "info")


def _clean(value: Any) -> Any:
    """Defense-in-depth: redact secrets from any serialized string."""
    if value is None:
        return None
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, tuple):
        return [_clean(v) for v in value]
    return value


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()


def _scan_status(scan: Scan) -> str:
    return _clean(scan.status) or "unknown"


def _severity_breakdown(findings: Iterable[Finding]) -> dict[str, int]:
    counts = dict.fromkeys(SEVERITY_ORDER, 0)
    for finding in findings:
        sev = (finding.severity or "info").lower()
        counts[sev] = counts.get(sev, 0) + 1
    return counts


def _finding_payload(finding: Finding) -> dict[str, Any]:
    return {
        "id": finding.id,
        "rule_id": _clean(finding.rule_id),
        "title": _clean(finding.title),
        "severity": _clean(finding.severity),
        "category": _clean(finding.category),
        "cwe": _clean(finding.cwe),
        "file": _clean(finding.path),
        "line": finding.line,
        "column": finding.column,
        "end_line": finding.end_line,
        "end_column": finding.end_column,
        "confidence": finding.confidence,
        "fingerprint": _clean(finding.fingerprint),
        "evidence": {"snippet": _clean(finding.snippet)},
        "remediation": _clean(finding.remediation),
        "details": _clean(finding.details),
    }


def _scan_metadata(scan: Scan) -> dict[str, Any]:
    findings = scan.open_findings
    coverage = dict(scan.coverage or {})
    # Avoid leaking internal filesystem paths beyond what the record contains;
    # sanitize all string fields.
    return {
        "scan_id": _clean(scan.id),
        "project_id": None,  # not modeled in current schema
        "status": _scan_status(scan),
        "label": _clean(scan.label),
        "target_name": _clean(scan.target_name),
        "created_at": _iso(scan.created_at),
        "queued_at": _iso(scan.queued_at),
        "started_at": _iso(scan.started_at),
        "cancelled_at": _iso(scan.cancelled_at),
        "completed_at": _iso(scan.completed_at),
        "duration_ms": scan.duration_ms,
        "files_discovered": scan.files_discovered,
        "files_scanned": scan.files_scanned,
        "files_skipped": scan.files_skipped,
        "findings_count": len(findings),
        "ignored_count": scan.dismissed_count or 0,
        "severity_counts": _clean(scan.severity_counts) or _severity_breakdown(findings),
        "coverage": _clean(coverage),
        "error": _clean(scan.error),
        "error_code": _clean(scan.error_code),
        "scanner_engines": [
            {
                "name": "Securebox",
                "components": ["secret-scanner", "pattern-scanner", "package-scanner"],
            }
        ],
    }


def generate_json_report(scan: Scan, comparison: dict[str, Any] | None = None) -> dict[str, Any]:
    findings = sorted(
        scan.open_findings,
        key=lambda f: (
            SEVERITY_ORDER.index(f.severity) if f.severity in SEVERITY_ORDER else 99,
            f.path or "",
            f.line or 0,
            f.id or 0,
        ),
    )
    report: dict[str, Any] = {
        "report_type": "securebox_scan_report",
        "format": "json",
        "scan": _scan_metadata(scan),
        "summary": {
            "status": _scan_status(scan),
            "total_findings": len(findings),
            "severity_breakdown": _severity_breakdown(findings),
            "is_complete": _scan_status(scan) == "completed",
        },
        "findings": [_finding_payload(f) for f in findings],
    }
    if comparison is not None:
        report["comparison"] = _clean(comparison)
    return report


def generate_markdown_report(scan: Scan, comparison: dict[str, Any] | None = None) -> str:
    data = generate_json_report(scan, comparison)
    scan_meta = data["scan"]
    findings = data["findings"]
    breakdown = data["summary"]["severity_breakdown"]
    lines: list[str] = []
    lines.append("# Securebox Scan Report")
    lines.append("")
    lines.append("## Executive Summary")
    lines.append("")
    status = scan_meta["status"]
    total = data["summary"]["total_findings"]
    lines.append(f"- **Scan ID:** {scan_meta['scan_id']}")
    if scan_meta.get("project_id") is not None:
        lines.append(f"- **Project ID:** {scan_meta['project_id']}")
    lines.append(f"- **Status:** {status}")
    lines.append(f"- **Total findings:** {total}")
    if scan_meta["ignored_count"]:
        lines.append(f"- **Ignored by the team:** {scan_meta['ignored_count']}")
    complete = "yes" if data["summary"]["is_complete"] else "no"
    lines.append(f"- **Completed successfully:** {complete}")
    if scan_meta.get("error"):
        lines.append(f"- **Error:** {scan_meta['error']}")
    lines.append("")
    lines.append("## Scan Metadata")
    lines.append("")
    for key in (
        "label",
        "target_name",
        "created_at",
        "completed_at",
        "duration_ms",
        "files_discovered",
        "files_scanned",
        "files_skipped",
    ):
        val = scan_meta.get(key)
        if val is not None and val != "":
            lines.append(f"- **{key.replace('_', ' ').title()}:** {val}")
    lines.append("")
    lines.append("## Severity Breakdown")
    lines.append("")
    lines.append("| Severity | Count |")
    lines.append("|---|---:|")
    for sev in SEVERITY_ORDER:
        lines.append(f"| {sev} | {breakdown.get(sev, 0)} |")
    lines.append("")
    lines.append("## Coverage and Limitations")
    lines.append("")
    cov = scan_meta.get("coverage") or {}
    if cov:
        discovered = cov.get("files_discovered", scan_meta.get("files_discovered"))
        lines.append(f"- **Files discovered:** {discovered}")
        lines.append(
            f"- **Files scanned:** {cov.get('files_scanned', scan_meta.get('files_scanned'))}"
        )
        lines.append(
            f"- **Files skipped:** {cov.get('files_skipped', scan_meta.get('files_skipped'))}"
        )
        if cov.get("truncated"):
            lines.append("- **Coverage truncated:** yes")
        for note in cov.get("notes") or []:
            lines.append(f"- **Note:** {note}")
        for skipped in (cov.get("skipped") or [])[:50]:
            reason = skipped.get("reason", "unknown")
            path = skipped.get("path", "")
            lines.append(f"- **Skipped ({reason}):** {path}")
    else:
        lines.append("- No coverage metadata recorded.")
    if not data["summary"]["is_complete"]:
        lines.append(
            "- **Limitation:** Scan did not complete successfully; findings may be incomplete."
        )
    lines.append("")
    lines.append("## Findings")
    lines.append("")
    if not findings:
        lines.append("No findings were recorded for this scan.")
    else:
        for idx, f in enumerate(findings, start=1):
            lines.append(f"### {idx}. [{f['severity']}] {f['title']} ({f['rule_id']})")
            lines.append("")
            lines.append(f"- **Category:** {f.get('category')}")
            if f.get("cwe"):
                lines.append(f"- **CWE:** {f['cwe']}")
            lines.append(f"- **Location:** `{f.get('file')}:{f.get('line')}:{f.get('column')}`")
            lines.append(f"- **Confidence:** {f.get('confidence')}%")
            fp = f.get("fingerprint")
            if fp:
                lines.append(f"- **Fingerprint:** `{fp}`")
            lines.append("")
            lines.append("**Description**")
            lines.append("")
            lines.append(f"{f.get('title')}")
            lines.append("")
            ev = (f.get("evidence") or {}).get("snippet")
            if ev:
                lines.append("**Sanitized Evidence**")
                lines.append("")
                lines.append("```text")
                lines.append(str(ev))
                lines.append("```")
                lines.append("")
            advisories = (f.get("details") or {}).get("advisories") or []
            if advisories:
                lines.append("**Published Vulnerabilities**")
                lines.append("")
                for item in advisories:
                    link = f"https://osv.dev/vulnerability/{item['id']}"
                    summary = item.get("summary") or "No summary"
                    lines.append(f"- [{item['name']}]({link}) ({item['severity']}): {summary}")
                lines.append("")
            if f.get("remediation"):
                lines.append("**Recommended Remediation**")
                lines.append("")
                lines.append(str(f["remediation"]))
                lines.append("")
    lines.append("## Scanner Engines")
    lines.append("")
    for engine in scan_meta.get("scanner_engines") or []:
        comps = ", ".join(engine.get("components") or [])
        lines.append(f"- **{engine.get('name')}**: {comps}")
    lines.append("")
    if comparison is not None:
        lines.extend(_markdown_comparison(comparison))
    return "\n".join(lines)


def _markdown_comparison(comparison: dict[str, Any]) -> list[str]:
    counts = comparison.get("counts") or {}
    base = comparison.get("base") or {}
    head = comparison.get("head") or {}
    lines = ["## Changes Since Baseline", ""]
    lines.append(f"- **Baseline scan:** {base.get('scan_id')}")
    lines.append(f"- **Baseline findings:** {base.get('findings_count', 0)}")
    lines.append(f"- **Current findings:** {head.get('findings_count', 0)}")
    lines.append(f"- **New:** {counts.get('new', 0)}")
    lines.append(f"- **Fixed:** {counts.get('fixed', 0)}")
    lines.append(f"- **Reopened:** {counts.get('reopened', 0)}")
    lines.append(f"- **Unchanged:** {counts.get('unchanged', 0)}")
    lines.append(f"- **Net change:** {counts.get('net_change', 0)}")
    lines.append("")
    sections = (
        ("new", "New Findings"),
        ("reopened", "Reopened Findings"),
        ("fixed", "Fixed Findings"),
    )
    for key, title in sections:
        entries = comparison.get(key) or []
        if not entries:
            continue
        lines.append(f"### {title}")
        lines.append("")
        for entry in entries:
            lines.append(
                f"- [{entry.get('severity')}] {entry.get('title')} "
                f"({entry.get('rule_id')}) at "
                f"`{entry.get('path')}:{entry.get('line')}`"
            )
        lines.append("")
    if comparison.get("truncated"):
        lines.append("_The comparison list was truncated._")
        lines.append("")
    return lines


def generate_sarif_report(scan: Scan, comparison: dict[str, Any] | None = None) -> dict[str, Any]:
    findings = scan.open_findings
    rules: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []

    for finding in findings:
        rule_id = _clean(finding.rule_id) or "unknown"
        if rule_id not in rules:
            # Titles of package findings name one package; the rule covers them all.
            package = finding.rule_id == PACKAGE_RULE.id
            title = PACKAGE_RULE.title if package else _clean(finding.title) or rule_id
            remediation = (
                PACKAGE_RULE.remediation if package else _clean(finding.remediation) or title
            )
            rules[rule_id] = {
                "id": rule_id,
                "name": title,
                "shortDescription": {"text": title},
                "fullDescription": {"text": remediation},
                "defaultConfiguration": {"level": LEVELS.get(finding.severity, "warning")},
                "properties": {
                    "category": _clean(finding.category),
                    "cwe": _clean(finding.cwe),
                    "severity": _clean(finding.severity),
                },
            }
        path = _clean(finding.path) or ""
        uri = quote(path, safe="/")
        snippet = _clean(finding.snippet) or ""
        message = _clean(f"{finding.title} in {finding.path}")
        result: dict[str, Any] = {
            "ruleId": rule_id,
            "level": LEVELS.get(finding.severity, "warning"),
            "message": {"text": message},
            "locations": [
                {
                    "physicalLocation": {
                        "artifactLocation": {"uri": uri},
                        "region": {
                            "startLine": max(1, int(finding.line or 1)),
                            "startColumn": max(1, int(finding.column or 1)),
                            "endLine": max(1, int(finding.end_line or finding.line or 1)),
                            "snippet": {"text": snippet},
                        },
                    }
                }
            ],
            "partialFingerprints": {"securebox/v1": _clean(finding.fingerprint) or ""},
            "properties": {
                "severity": _clean(finding.severity),
                "category": _clean(finding.category),
                "confidence": finding.confidence,
                "sanitizedEvidence": snippet,
                "remediation": _clean(finding.remediation),
            },
        }
        results.append(result)

    status = _scan_status(scan)
    run_properties: dict[str, Any] = {
        "scanId": _clean(scan.id),
        "scanStatus": status,
        "filesScanned": scan.files_scanned,
        "filesSkipped": scan.files_skipped,
        "coverage": _clean(scan.coverage),
        "isComplete": status == "completed",
    }
    if comparison is not None:
        run_properties["baselineComparison"] = _clean(comparison)
    return {
        "$schema": SARIF_SCHEMA,
        "version": SARIF_VERSION,
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "Securebox",
                        "informationUri": "https://github.com/Vishwa-manikandan/Secure-Box",
                        "semanticVersion": "0.1.0",
                        "rules": list(rules.values()),
                    }
                },
                "automationDetails": {"id": f"securebox/scan/{_clean(scan.id)}"},
                "invocations": [
                    {
                        "executionSuccessful": status == "completed",
                        "properties": {"scanStatus": status},
                    }
                ],
                "results": results,
                "properties": run_properties,
            }
        ],
    }


def validate_sarif_structure(document: dict[str, Any]) -> list[str]:
    """Lightweight structural validation for SARIF 2.1.0 required shape."""
    errors: list[str] = []
    if document.get("version") != SARIF_VERSION:
        errors.append("version must be 2.1.0")
    if not isinstance(document.get("runs"), list) or not document["runs"]:
        errors.append("runs must be a non-empty list")
        return errors
    for i, run in enumerate(document["runs"]):
        if not isinstance(run, dict):
            errors.append(f"runs[{i}] must be an object")
            continue
        tool = run.get("tool")
        if not isinstance(tool, dict) or not isinstance(tool.get("driver"), dict):
            errors.append(f"runs[{i}].tool.driver is required")
        else:
            driver = tool["driver"]
            if not driver.get("name"):
                errors.append(f"runs[{i}].tool.driver.name is required")
            if "rules" in driver and not isinstance(driver["rules"], list):
                errors.append(f"runs[{i}].tool.driver.rules must be a list")
        results = run.get("results")
        if not isinstance(results, list):
            errors.append(f"runs[{i}].results must be a list")
            continue
        for j, result in enumerate(results):
            if not isinstance(result, dict):
                errors.append(f"runs[{i}].results[{j}] must be an object")
                continue
            if not result.get("ruleId"):
                errors.append(f"runs[{i}].results[{j}].ruleId is required")
            msg = result.get("message")
            if not isinstance(msg, dict) or "text" not in msg:
                errors.append(f"runs[{i}].results[{j}].message.text is required")
            locs = result.get("locations")
            if not isinstance(locs, list):
                errors.append(f"runs[{i}].results[{j}].locations must be a list")
                continue
            for k, loc in enumerate(locs):
                phys = (loc or {}).get("physicalLocation") if isinstance(loc, dict) else None
                if not isinstance(phys, dict):
                    errors.append(
                        f"runs[{i}].results[{j}].locations[{k}].physicalLocation required"
                    )
                    continue
                art = phys.get("artifactLocation")
                if not isinstance(art, dict) or "uri" not in art:
                    errors.append(
                        f"runs[{i}].results[{j}].locations[{k}].artifactLocation.uri required"
                    )
                region = phys.get("region")
                if (
                    isinstance(region, dict)
                    and "startLine" in region
                    and (not isinstance(region["startLine"], int) or region["startLine"] < 1)
                ):
                    errors.append(f"runs[{i}].results[{j}].region.startLine must be >= 1")
    return errors


def render_report(
    scan: Scan, fmt: str, comparison: dict[str, Any] | None = None
) -> tuple[bytes, str, str]:
    normalized = (fmt or "").lower().strip()
    if normalized == "md":
        normalized = "markdown"
    if normalized not in {"json", "markdown", "sarif"}:
        raise ValueError(f"Unsupported format: {fmt}")

    scan_id = str(scan.id)
    if normalized == "json":
        body = json.dumps(
            generate_json_report(scan, comparison), indent=2, ensure_ascii=False
        ).encode("utf-8")
        return body, "application/json; charset=utf-8", f"securebox-{scan_id}.json"
    if normalized == "markdown":
        body = generate_markdown_report(scan, comparison).encode("utf-8")
        return body, "text/markdown; charset=utf-8", f"securebox-{scan_id}.md"
    sarif = generate_sarif_report(scan, comparison)
    body = json.dumps(sarif, indent=2, ensure_ascii=False).encode("utf-8")
    return body, "application/sarif+json", f"securebox-{scan_id}.sarif"
