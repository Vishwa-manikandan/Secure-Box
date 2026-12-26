import json
from collections import Counter
from collections.abc import Sequence

from app.models.all_models import Finding, Scan

SEVERITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]


def _cell(value: object) -> str:
    """File names come from the scanned repository; keep them from breaking the table."""
    return str(value).replace("\\", "\\\\").replace("|", "\\|").replace("`", "'").replace("\n", " ")


class ReportGenerator:
    def __init__(self, scan: Scan, findings: Sequence[Finding]):
        self.scan = scan
        self.findings = findings
        self.counts = Counter(f.severity for f in findings)

    def to_json(self) -> str:
        return json.dumps({
            "project_id": self.scan.project_id,
            "scan_id": self.scan.id,
            "completed_at": self.scan.completed_at.isoformat() + "Z",
            "coverage": self.scan.coverage,
            "summary": self.scan.summary,
            "stats": {"total": len(self.findings), **{s.lower(): self.counts[s] for s in SEVERITIES}},
            "findings": [{
                "id": f.id,
                "rule_id": f.rule_id,
                "severity": f.severity,
                "file": f.file_path,
                "line": f.line_number,
                "description": f.description,
                "remediation": f.remediation,
                "status": f.status.value,
            } for f in self.findings],
        }, indent=2)

    def to_markdown(self) -> str:
        return "\n".join([
            "# Securebox security report",
            "",
            f"- Scan: {self.scan.id}",
            f"- Completed: {self.scan.completed_at:%Y-%m-%d %H:%M} UTC",
            f"- Coverage: {self.scan.coverage:.0%}",
            "",
            self.scan.summary or "",
            "",
            "## Severity",
            "",
            *[f"- {s.capitalize()}: {self.counts[s]}" for s in SEVERITIES],
            "",
            "## Findings",
            "",
            "| Severity | File | Line | Description | Status |",
            "|---|---|---|---|---|",
            *[
                f"| {f.severity.capitalize()} | `{_cell(f.file_path)}` | {f.line_number} "
                f"| {_cell(f.description)} | {f.status.value} |"
                for f in self.findings
            ],
            "",
        ])

    def to_sarif(self) -> str:
        return json.dumps({
            "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "version": "2.1.0",
            "runs": [{
                "tool": {"driver": {"name": "Securebox", "version": "1.0.0"}},
                "results": [{
                    "ruleId": f.rule_id,
                    "level": "error" if f.severity in ("CRITICAL", "HIGH") else "warning",
                    "message": {"text": f.description},
                    "locations": [{"physicalLocation": {
                        "artifactLocation": {"uri": f.file_path},
                        "region": {"startLine": f.line_number},
                    }}],
                } for f in self.findings],
            }],
        }, indent=2)
