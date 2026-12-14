"""Deterministic explanation and patch planning for one finding.

Only rules with a safe, mechanical fix produce a patch. Secrets and personal
data never do: their raw values must not be copied into a diff, and they need
human review and rotation.
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Callable
from dataclasses import dataclass

from app.db.models import Finding
from app.scanners.dependencies import ADVISORIES, normalize_package
from app.scanners.rules import ALL_RULES

RULES_BY_ID = {rule.id: rule for rule in ALL_RULES}
ADVISORY_BY_RULE = {advisory.rule.id: advisory for advisory in ADVISORIES}

LineFixer = Callable[[str], str | None]


@dataclass(frozen=True, slots=True)
class FileChange:
    path: str
    original: str
    updated: str
    diff: str


@dataclass(frozen=True, slots=True)
class Proposal:
    explanation: str
    impact: str
    patch: str | None
    changes: tuple[FileChange, ...]
    manual_steps: tuple[str, ...]


def _sub(pattern: str, replacement: str) -> LineFixer:
    compiled = re.compile(pattern)

    def fix(line: str) -> str | None:
        if not compiled.search(line):
            return None
        return compiled.sub(replacement, line)

    return fix


LINE_FIXERS: dict[str, LineFixer] = {
    "SEC-PY-004": _sub(r"\bshell\s*=\s*True\b", "shell=False"),
    "SEC-PY-006": _sub(r"\byaml\s*\.\s*load\s*\(", "yaml.safe_load("),
    "SEC-PY-007": _sub(r"\bverify\s*=\s*False\b", "verify=True"),
    "SEC-PY-008": _sub(r"\bhashlib\s*\.\s*(?:md5|sha1)\s*\(", "hashlib.sha256("),
    "SEC-JS-005": _sub(r"\.innerHTML\s*=", ".textContent ="),
    "SEC-GEN-001": _sub(r"(\brejectUnauthorized\b\s*:\s*)false", r"\1true"),
}

IMPACT_BY_CATEGORY = {
    "secret": (
        "A live credential in the repository lets anyone with read access use the "
        "service, and it stays usable after the file is changed. Rotate it first."
    ),
    "confidential_data": (
        "Personal or payment data in the repository can break privacy duties. Treat "
        "the exposed records as leaked."
    ),
    "dependency": (
        "The declared version falls inside a known advisory range. Installing it "
        "reintroduces the published weakness."
    ),
    "insecure_code": (
        "The pattern can become exploitable when its input is attacker controlled. "
        "Review the call site before merging the patch."
    ),
}


def _diff(relative_path: str, original: str, updated: str) -> str:
    return "".join(
        difflib.unified_diff(
            original.splitlines(keepends=True),
            updated.splitlines(keepends=True),
            fromfile=f"a/{relative_path}",
            tofile=f"b/{relative_path}",
            n=3,
        )
    )


def _line_change(finding: Finding, text: str) -> FileChange | None:
    fixer = LINE_FIXERS.get(finding.rule_id)
    if fixer is None:
        return None
    lines = text.splitlines(keepends=True)
    if not 1 <= finding.line <= len(lines):
        return None
    current = lines[finding.line - 1]
    body = current.rstrip("\r\n")
    fixed = fixer(body)
    if fixed is None or fixed == body:
        return None
    lines[finding.line - 1] = fixed + current[len(body) :]
    updated = "".join(lines)
    return FileChange(
        path=finding.path,
        original=text,
        updated=updated,
        diff=_diff(finding.path, text, updated),
    )


def _dependency_change(finding: Finding, text: str) -> FileChange | None:
    advisory = ADVISORY_BY_RULE.get(finding.rule_id)
    if advisory is None:
        return None
    lines = text.splitlines(keepends=True)
    if not 1 <= finding.line <= len(lines):
        return None
    line = lines[finding.line - 1]
    package = re.escape(normalize_package(advisory.package))
    lowered = finding.path.lower()
    if lowered.endswith("package.json"):
        pattern = re.compile(rf'("{package}"\s*:\s*")[^"]+(")')
        replacement = rf"\g<1>^{advisory.fixed_version}\g<2>"
    elif lowered.endswith(".toml"):
        pattern = re.compile(rf'(?i)(\b{package}\b["\']?\s*=\s*["\']?)[~^<>=! ]*[\w.!+-]+')
        replacement = rf"\g<1>{advisory.fixed_version}"
    else:
        pattern = re.compile(rf"(?i)(\b{package}\b\s*(?:\[[^\]]*\])?\s*==\s*)[\w.!+-]+")
        replacement = rf"\g<1>{advisory.fixed_version}"
    updated_line = pattern.sub(replacement, line)
    if updated_line == line:
        return None
    lines[finding.line - 1] = updated_line
    updated = "".join(lines)
    return FileChange(
        path=finding.path,
        original=text,
        updated=updated,
        diff=_diff(finding.path, text, updated),
    )


def _explain(finding: Finding) -> tuple[str, str]:
    rule = RULES_BY_ID.get(finding.rule_id)
    title = rule.title if rule else finding.title
    description = rule.description if rule else ""
    explanation = (
        f"{title}. {description} Detected at {finding.path}:{finding.line}:"
        f"{finding.column} with {finding.confidence}% confidence."
    ).strip()
    impact = IMPACT_BY_CATEGORY.get(finding.category, IMPACT_BY_CATEGORY["insecure_code"])
    return explanation, impact


def build_proposal(
    finding: Finding,
    text: str,
    ai_text: tuple[str, str] | None = None,
) -> Proposal:
    rule = RULES_BY_ID.get(finding.rule_id)
    change: FileChange | None = None
    if finding.rule_id.startswith("DEP-"):
        change = _dependency_change(finding, text)
    elif finding.category not in {"secret", "confidential_data"}:
        change = _line_change(finding, text)

    manual_steps: list[str] = []
    if rule and rule.remediation:
        manual_steps.append(rule.remediation)
    if finding.category == "secret":
        manual_steps.append(
            "Revoke or rotate the credential, purge it from Git history and load it "
            "from a secret manager. The engine does not copy secret values."
        )
    elif finding.category == "confidential_data":
        manual_steps.append(
            "Remove the value, purge it from history and keep personal or payment "
            "data outside the repository."
        )
    if finding.category == "dependency" and change is not None:
        manual_steps.append("Run the package manager again to refresh the lockfile.")

    explanation, impact = _explain(finding)
    if ai_text is not None:
        explanation, impact = ai_text
    if change is None:
        explanation = f"{explanation} No safe automatic patch exists for this rule."
        impact = f"{impact} Manual review is required."

    return Proposal(
        explanation=explanation,
        impact=impact,
        patch=change.diff if change else None,
        changes=(change,) if change else (),
        manual_steps=tuple(dict.fromkeys(step for step in manual_steps if step)),
    )
