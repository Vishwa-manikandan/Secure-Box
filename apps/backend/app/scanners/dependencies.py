"""Offline dependency checks against a bundled advisory catalog.

The catalog is deliberately small and curated. Manifests are read as text; no
package manager runs and no network call is made. Each advisory lists the
first fixed version, so a finding means the declared version is in range.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.scanners.types import Finding, Rule, Severity, build_finding

CATEGORY = "dependency"
PYTHON = "python"
NPM = "npm"

MANIFEST_GLOBS = ("requirements*.txt", "pyproject.toml", "package.json")


@dataclass(frozen=True, slots=True)
class Advisory:
    rule: Rule
    package: str
    ecosystem: str
    fixed_version: str


def _advisory(
    rule_id: str,
    package: str,
    ecosystem: str,
    fixed_version: str,
    severity: Severity,
    cve: str,
    summary: str,
) -> Advisory:
    return Advisory(
        rule=Rule(
            id=rule_id,
            title=f"Vulnerable dependency: {package} < {fixed_version}",
            severity=severity,
            category=CATEGORY,
            description=f"{summary} Tracked as {cve}.",
            remediation=(
                f"Upgrade {package} to {fixed_version} or later and regenerate the lockfile."
            ),
            cwe="CWE-1104",
            file_globs=MANIFEST_GLOBS,
            confidence=90,
        ),
        package=package,
        ecosystem=ecosystem,
        fixed_version=fixed_version,
    )


ADVISORIES: tuple[Advisory, ...] = (
    _advisory(
        "DEP-PYYAML-5-4",
        "pyyaml",
        PYTHON,
        "5.4",
        Severity.HIGH,
        "CVE-2020-14343",
        "Unsafe YAML loading can execute arbitrary code.",
    ),
    _advisory(
        "DEP-REQUESTS-2-31-0",
        "requests",
        PYTHON,
        "2.31.0",
        Severity.MEDIUM,
        "CVE-2023-32681",
        "Proxy-Authorization headers can leak to the destination host.",
    ),
    _advisory(
        "DEP-JINJA2-3-1-3",
        "jinja2",
        PYTHON,
        "3.1.3",
        Severity.MEDIUM,
        "CVE-2024-22195",
        "Template rendering can inject HTML attributes.",
    ),
    _advisory(
        "DEP-DJANGO-4-2-14",
        "django",
        PYTHON,
        "4.2.14",
        Severity.MEDIUM,
        "CVE-2024-38875",
        "Crafted input can exhaust CPU while rendering text.",
    ),
    _advisory(
        "DEP-MINIMIST-1-2-6",
        "minimist",
        NPM,
        "1.2.6",
        Severity.CRITICAL,
        "CVE-2021-44906",
        "Prototype pollution can alter object behaviour.",
    ),
    _advisory(
        "DEP-LODASH-4-17-21",
        "lodash",
        NPM,
        "4.17.21",
        Severity.HIGH,
        "CVE-2021-23337",
        "Template input can reach a command execution sink.",
    ),
    _advisory(
        "DEP-AXIOS-1-6-0",
        "axios",
        NPM,
        "1.6.0",
        Severity.MEDIUM,
        "CVE-2023-45857",
        "A CSRF token can be sent to an unrelated origin.",
    ),
    _advisory(
        "DEP-EXPRESS-4-19-2",
        "express",
        NPM,
        "4.19.2",
        Severity.MEDIUM,
        "CVE-2024-29041",
        "URL parsing can redirect to an untrusted host.",
    ),
)

ADVISORY_BY_PACKAGE: dict[tuple[str, str], Advisory] = {
    (advisory.ecosystem, advisory.package): advisory for advisory in ADVISORIES
}

REQUIREMENTS_ENTRY = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*==\s*([A-Za-z0-9.!+_-]+)"
)
PYPROJECT_ENTRY = re.compile(
    r"""^\s*["']?([A-Za-z0-9][A-Za-z0-9._-]*)["']?\s*(?:==|=)\s*"""
    r"""["']?[~^<>=! ]*(\d[^\s"',#]*)"""
)
NPM_ENTRY = re.compile(r'^\s*"([@A-Za-z0-9._/-]+)"\s*:\s*"([^"]+)"')


def normalize_package(name: str) -> str:
    return name.strip().lower().replace("_", "-")


def version_tuple(raw: str) -> tuple[int, ...] | None:
    match = re.search(r"(\d+(?:\.\d+)*)", raw)
    if not match:
        return None
    return tuple(int(part) for part in match.group(1).split("."))


def is_below(version: str, fixed_version: str) -> bool:
    left = version_tuple(version)
    right = version_tuple(fixed_version)
    if left is None or right is None:
        return False
    width = max(len(left), len(right))
    return left + (0,) * (width - len(left)) < right + (0,) * (width - len(right))


def _ecosystem_for(relative_path: str) -> str | None:
    name = Path(relative_path).name.lower()
    if name.startswith("requirements") and name.endswith(".txt"):
        return PYTHON
    if name == "pyproject.toml":
        return PYTHON
    if name == "package.json":
        return NPM
    return None


def _declared_version(raw: str) -> tuple[str, bool]:
    """Return (version, exact) for a manifest version expression."""
    value = raw.strip()
    exact = re.match(r"^\d", value) is not None
    return value, exact


def _manifest_entries(
    ecosystem: str, relative_path: str, text: str
) -> list[tuple[int, str, str, bool]]:
    entries: list[tuple[int, str, str, bool]] = []
    suffix = Path(relative_path).suffix.lower()
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if ecosystem == PYTHON and suffix == ".toml":
            match = PYPROJECT_ENTRY.match(line)
        elif ecosystem == PYTHON:
            match = REQUIREMENTS_ENTRY.match(line)
        elif suffix == ".json":
            match = NPM_ENTRY.match(line)
        else:
            match = None
        if not match:
            continue
        package = normalize_package(match.group(1))
        version, exact = _declared_version(match.group(2))
        entries.append((number, package, version, exact))
    return entries


def scan_for_dependencies(relative_path: str, text: str) -> list[Finding]:
    ecosystem = _ecosystem_for(relative_path)
    if ecosystem is None:
        return []

    findings: list[Finding] = []
    seen: set[tuple[str, int]] = set()

    entries = _manifest_entries(ecosystem, relative_path, text)
    if ecosystem == NPM:
        # Only dependency maps can hold installable versions for advisories.
        try:
            document = json.loads(text)
        except ValueError:
            document = None
        if isinstance(document, dict):
            declared: set[tuple[str, str]] = set()
            for section in ("dependencies", "devDependencies", "optionalDependencies"):
                block = document.get(section)
                if isinstance(block, dict):
                    for package, version in block.items():
                        if isinstance(version, str):
                            declared.add((normalize_package(package), version))
            entries = [entry for entry in entries if (entry[1], entry[2]) in declared]
        else:
            entries = []

    for number, package, version, exact in entries:
        advisory = ADVISORY_BY_PACKAGE.get((ecosystem, package))
        if advisory is None or not is_below(version, advisory.fixed_version):
            continue
        key = (advisory.rule.id, number)
        if key in seen:
            continue
        seen.add(key)
        line = text.splitlines()[number - 1]
        findings.append(
            build_finding(
                advisory.rule,
                relative_path,
                number,
                1,
                line.strip()[:240],
                confidence=advisory.rule.confidence if exact else 75,
                end_line=number,
            )
        )

    return findings


def dependency_rules() -> tuple[Rule, ...]:
    return tuple(advisory.rule for advisory in ADVISORIES)
