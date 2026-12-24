"""Deterministic explanation and patch planning for one finding.

Only rules with a safe, mechanical fix produce a patch. Secrets and personal
data never do: they need human review and rotation. Raw values must not be
copied into a diff either, so the diff context stops before any line that holds
one, and a line that mixes a fixable pattern with a secret gets manual steps.
"""

from __future__ import annotations

import difflib
import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass

from app.db.models import Finding
from app.scanners.confidential import scan_for_confidential
from app.scanners.dependencies import ADVISORIES, normalize_package
from app.scanners.rules import ALL_RULES
from app.scanners.secrets import scan_for_secrets

RULES_BY_ID = {rule.id: rule for rule in ALL_RULES}
ADVISORY_BY_RULE = {advisory.rule.id: advisory for advisory in ADVISORIES}

LineFixer = Callable[[str], str | None]


@dataclass(frozen=True, slots=True)
class FileChange:
    """One replaced line. The rest of the file is identified by digest only, so
    storing a change never stores source code that may contain credentials."""

    path: str
    line: int
    before: str
    after: str
    digest: str
    diff: str = ""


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


def _safe_yaml(line: str) -> str | None:
    """Rewrite only a complete one-argument call: safe_load() accepts no Loader."""
    if re.search(r"\bLoader\b", line) or line.count("(") != line.count(")"):
        return None
    return _sub(r"\byaml\s*\.\s*load\s*\(", "yaml.safe_load(")(line)


LINE_FIXERS: dict[str, LineFixer] = {
    "SEC-PY-004": _sub(r"\bshell\s*=\s*True\b", "shell=False"),
    "SEC-PY-006": _safe_yaml,
    "SEC-PY-007": _sub(r"\bverify\s*=\s*False\b", "verify=True"),
    "SEC-PY-008": _sub(r"\bhashlib\s*\.\s*(?:md5|sha1)\s*\(", "hashlib.sha256("),
    "SEC-JS-005": _sub(r"\.innerHTML\s*=", ".textContent ="),
    "SEC-GEN-001": _sub(r"(\brejectUnauthorized\b\s*:\s*)false", r"\1true"),
}

# What a patch can change for working code. Shown with the patch.
PATCH_CAUTIONS: dict[str, str] = {
    "SEC-PY-004": (
        'After you apply the patch, pass the command as a list, such as ["git", "status"]. '
        "A command in one string stops working without the shell."
    ),
    "SEC-PY-006": "Check that the file holds plain data. Custom YAML tags are now refused.",
    "SEC-PY-007": "Check the connection. A server with a self-signed certificate is now refused.",
    "SEC-PY-008": "Hashes that you stored before no longer match. Plan how to replace them.",
    "SEC-JS-005": "Check the page. HTML tags in this value are now shown as text.",
    "SEC-GEN-001": "Check the connection. A server with a self-signed certificate is now refused.",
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


DIFF_CONTEXT = 3


def text_digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="surrogateescape")).hexdigest()


def _sensitive_lines(relative_path: str, text: str) -> set[int]:
    findings = [*scan_for_secrets(relative_path, text), *scan_for_confidential(relative_path, text)]
    return {
        line
        for finding in findings
        for line in range(finding.line, (finding.end_line or finding.line) + 1)
    }


def _replace_line(finding: Finding, text: str, updated_line: str) -> FileChange | None:
    lines = text.splitlines(keepends=True)
    current = lines[finding.line - 1]
    sensitive = _sensitive_lines(finding.path, text)
    if finding.line in sensitive or not _is_unicode(current):
        return None
    nearest = min((abs(line - finding.line) for line in sensitive), default=DIFF_CONTEXT + 1)
    updated = [*lines]
    updated[finding.line - 1] = updated_line
    diff = "".join(
        line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n"
        for line in difflib.unified_diff(
            lines,
            updated,
            fromfile=f"a/{finding.path}",
            tofile=f"b/{finding.path}",
            n=min(DIFF_CONTEXT, nearest - 1),
        )
    )
    return FileChange(
        path=finding.path,
        line=finding.line,
        before=current,
        after=updated_line,
        digest=text_digest(text),
        # Context lines in another encoding are shown with replacement marks.
        diff=diff.encode("utf-8", errors="replace").decode("utf-8"),
    )


def _is_unicode(text: str) -> bool:
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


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
    return _replace_line(finding, text, fixed + current[len(body) :])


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
    return _replace_line(finding, text, updated_line)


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
    if change is not None and finding.rule_id in PATCH_CAUTIONS:
        manual_steps.append(PATCH_CAUTIONS[finding.rule_id])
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
        explanation = f"{explanation} No safe automatic patch exists for this finding."
        impact = f"{impact} Manual review is required."

    return Proposal(
        explanation=explanation,
        impact=impact,
        patch=change.diff if change else None,
        changes=(change,) if change else (),
        manual_steps=tuple(dict.fromkeys(step for step in manual_steps if step)),
    )
