"""Find packages with published vulnerabilities, using the public OSV database.

Only package names and versions leave the server, never code or file names. If
the database cannot be reached the scan says that packages were not checked;
it never reports them as safe.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections import OrderedDict
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from app.scanners.packages import NPM, PACKAGE_FILES, PYPI, PackageRef, normalize_python
from app.scanners.types import SEVERITY_ORDER, Finding, Rule, Severity, build_finding

logger = logging.getLogger(__name__)

BATCH = 500
MAX_DETAILS = 1_500
MAX_CACHED = 20_000
DETAIL_THREADS = 12
BUDGET_SECONDS = 45.0
_ID = re.compile(r"^[A-Za-z0-9._:-]{3,80}$")

PACKAGE_RULE = Rule(
    id="DEP-KNOWN-VULN",
    title="Package with known vulnerabilities",
    severity=Severity.HIGH,
    category="dependency",
    description=(
        "The installed version of a package has published security problems. Checked against "
        "the OSV database for npm, PyPI, crates.io, Go, RubyGems, Packagist and Maven."
    ),
    remediation="Upgrade the package to a version without known problems.",
    cwe="CWE-1395",
    file_globs=PACKAGE_FILES,
    confidence=95,
)

_SEVERITY = {
    "CRITICAL": Severity.CRITICAL,
    "HIGH": Severity.HIGH,
    "MODERATE": Severity.MEDIUM,
    "MEDIUM": Severity.MEDIUM,
    "LOW": Severity.LOW,
}


class VulnerabilityDatabaseError(Exception):
    """The vulnerability database gave no usable answer."""


@dataclass(frozen=True, slots=True)
class Vulnerability:
    id: str
    aliases: frozenset[str]
    summary: str
    severity: Severity | None
    fixed: str | None


class VulnerabilityLookup(Protocol):
    def lookup(
        self, packages: Iterable[PackageRef]
    ) -> dict[tuple[str, str, str], list[Vulnerability]]: ...


def version_key(raw: str) -> tuple[tuple[int, ...], bool]:
    """Order releases by number. A pre-release comes before its release."""
    text = raw.lstrip("vV=").split("+", 1)[0]
    match = re.match(r"\d+(?:\.\d+)*", text)
    if match is None:
        return (), False
    numbers = [int(part) for part in match.group().split(".")]
    while numbers and numbers[-1] == 0:
        numbers.pop()
    rest = text[match.end() :].lower()
    final = not rest or re.match(r"^[.-]?(?:post|r|final|ga|sp)", rest) is not None
    return tuple(numbers), final


def _fixed_version(record: dict[str, Any], package: PackageRef) -> str | None:
    """The first release after ``package.version`` that repairs this problem."""
    version = version_key(package.version)
    candidates = []
    for affected in record.get("affected") or []:
        named = affected.get("package") or {}
        name = str(named.get("name") or "")
        if package.ecosystem == PYPI:
            name = normalize_python(name)
        if name != package.name or named.get("ecosystem") != package.ecosystem:
            continue
        for span in affected.get("ranges") or []:
            if span.get("type") == "GIT":
                continue
            candidates += [
                str(event["fixed"])
                for event in span.get("events") or []
                if "fixed" in event and version_key(str(event["fixed"])) > version
            ]
    return min(candidates, key=version_key, default=None)


def _vulnerability(record: dict[str, Any], package: PackageRef) -> Vulnerability | None:
    if record.get("withdrawn"):
        return None
    name = str(record.get("id") or "")
    label = str((record.get("database_specific") or {}).get("severity") or "").upper()
    text = str(record.get("summary") or record.get("details") or "").strip().split("\n", 1)[0]
    return Vulnerability(
        id=name,
        aliases=frozenset(str(item) for item in record.get("aliases") or []),
        summary=text[:200],
        # A "MAL" record means that the package itself is malware.
        severity=Severity.CRITICAL if name.startswith("MAL-") else _SEVERITY.get(label),
        fixed=_fixed_version(record, package),
    )


def _merge_aliases(items: list[Vulnerability]) -> list[Vulnerability]:
    """One problem is often published under several names. Keep the best record of each."""
    # GitHub's records carry a severity, so they come first.
    ordered = sorted(items, key=lambda item: (item.severity is None, item.id))
    kept: list[Vulnerability] = []
    seen: list[set[str]] = []
    for item in ordered:
        names = {item.id, *item.aliases}
        known = next((group for group in seen if group & names), None)
        if known is None:
            kept.append(item)
            seen.append(names)
        else:
            known |= names
    return kept


class OsvClient:
    """Lookup with a cache that is shared by all scans of this process."""

    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 15.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
            headers={"User-Agent": "Securebox"},
            transport=transport or httpx.HTTPTransport(retries=2),
        )
        self._cache: OrderedDict[tuple[str, str], dict[str, Any]] = OrderedDict()
        self._lock = threading.Lock()

    def close(self) -> None:
        self._client.close()

    def _request(self, method: str, path: str, **options: Any) -> dict[str, Any]:
        try:
            response = self._client.request(method, path, **options)
            response.raise_for_status()
            body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise VulnerabilityDatabaseError(type(exc).__name__) from exc
        if not isinstance(body, dict):
            raise VulnerabilityDatabaseError("unexpected answer")
        return body

    def _record(self, vulnerability: tuple[str, str], deadline: float) -> dict[str, Any]:
        with self._lock:
            if vulnerability in self._cache:
                self._cache.move_to_end(vulnerability)
                return self._cache[vulnerability]
        if time.monotonic() > deadline:
            raise VulnerabilityDatabaseError("too slow")
        record = self._request("GET", f"/v1/vulns/{vulnerability[0]}")
        # The long texts are not used, so they are not kept.
        slim = {
            key: record.get(key)
            for key in ("id", "aliases", "summary", "withdrawn", "database_specific")
        }
        slim["details"] = str(record.get("details") or "")[:300]
        slim["affected"] = [
            {"package": item.get("package"), "ranges": item.get("ranges")}
            for item in record.get("affected") or []
        ]
        with self._lock:
            self._cache[vulnerability] = slim
            while len(self._cache) > MAX_CACHED:
                self._cache.popitem(last=False)
        return slim

    def lookup(
        self, packages: Iterable[PackageRef]
    ) -> dict[tuple[str, str, str], list[Vulnerability]]:
        deadline = time.monotonic() + BUDGET_SECONDS
        unique = {package.key: package for package in packages}
        found: dict[tuple[str, str, str], list[tuple[str, str]]] = {}
        keys = list(unique)
        for start in range(0, len(keys), BATCH):
            if time.monotonic() > deadline:
                raise VulnerabilityDatabaseError("too slow")
            chunk = keys[start : start + BATCH]
            queries = [
                {"package": {"ecosystem": ecosystem, "name": name}, "version": version}
                for ecosystem, name, version in chunk
            ]
            body = self._request("POST", "/v1/querybatch", json={"queries": queries})
            results = body.get("results")
            if not isinstance(results, list) or len(results) != len(chunk):
                raise VulnerabilityDatabaseError("unexpected answer")
            for key, result in zip(chunk, results, strict=True):
                ids = [
                    (str(item.get("id")), str(item.get("modified")))
                    for item in (result or {}).get("vulns") or []
                    if _ID.match(str(item.get("id")))
                ]
                if ids:
                    found[key] = ids
        wanted = list(dict.fromkeys(item for ids in found.values() for item in ids))
        if len(wanted) > MAX_DETAILS:
            raise VulnerabilityDatabaseError("too many results")
        with ThreadPoolExecutor(max_workers=DETAIL_THREADS) as pool:
            answers = pool.map(lambda item: self._record(item, deadline), wanted)
            records = dict(zip(wanted, answers, strict=True))
        return {
            key: _merge_aliases(
                [
                    item
                    for name in ids
                    if (item := _vulnerability(records[name], unique[key])) is not None
                ]
            )
            for key, ids in found.items()
        }


def _advice(package: PackageRef, target: str | None, total: int, open_ended: int) -> str:
    if target is None:
        return (
            f"No repaired version of {package.name} is published yet. Replace the package, or "
            "check whether you use the affected part."
        )
    text = f"Upgrade {package.name} to {target} or later."
    if open_ended:
        text += f" {open_ended} of the {total} problems have no repaired version yet."
    return text


def _public_name(item: Vulnerability) -> str:
    return next((name for name in sorted(item.aliases) if name.startswith("CVE-")), item.id)


def find_vulnerable_packages(
    packages: list[PackageRef], lookup: VulnerabilityLookup
) -> list[Finding]:
    """One finding per package and version of a file, with all its problems."""
    if not packages:
        return []
    results = lookup.lookup(packages)
    findings = []
    for package in packages:
        items = results.get(package.key) or []
        if not items:
            continue
        severity = min(
            (item.severity or Severity.MEDIUM for item in items), key=SEVERITY_ORDER.__getitem__
        )
        repaired = [item.fixed for item in items if item.fixed]
        target = max(repaired, key=version_key, default=None)
        count = len(items)
        finding = build_finding(
            PACKAGE_RULE,
            package.path,
            package.line,
            1,
            f"{package.name} {package.version}",
            confidence=PACKAGE_RULE.confidence if package.exact else 60,
            end_line=package.line,
        )
        finding.severity = severity
        finding.title = (
            f"{package.name} {package.version} has "
            f"{count} known {'vulnerability' if count == 1 else 'vulnerabilities'}"
        )[:200]
        finding.remediation = _advice(package, target, count, count - len(repaired))
        ranked = sorted(
            items, key=lambda item: (SEVERITY_ORDER[item.severity or Severity.MEDIUM], item.id)
        )
        finding.details = {
            "package": package.name,
            "ecosystem": package.ecosystem,
            "version": package.version,
            "fixed_version": target if len(repaired) == count else None,
            "advisories": [
                {
                    "id": item.id,
                    "name": _public_name(item),
                    "summary": item.summary,
                    "severity": (item.severity or Severity.MEDIUM).value,
                }
                for item in ranked[:25]
            ],
        }
        findings.append(finding)
    return findings


__all__ = [
    "NPM",
    "PACKAGE_RULE",
    "PYPI",
    "OsvClient",
    "Vulnerability",
    "VulnerabilityDatabaseError",
    "VulnerabilityLookup",
    "find_vulnerable_packages",
    "version_key",
]
