"""Read package names and versions from manifests and lockfiles.

Files are read as text. No package manager runs. A lockfile says exactly what
gets installed, so when one is present the manifest it belongs to is not used.
"""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from pathlib import PurePosixPath

NPM = "npm"
PYPI = "PyPI"
CRATES = "crates.io"
GO = "Go"
RUBYGEMS = "RubyGems"
PACKAGIST = "Packagist"
MAVEN = "Maven"


@dataclass(frozen=True, slots=True)
class PackageRef:
    ecosystem: str
    name: str
    version: str
    path: str
    line: int
    # False when only the lowest allowed version is known, as in "^1.2.0".
    exact: bool = True

    @property
    def key(self) -> tuple[str, str, str]:
        return self.ecosystem, self.name, self.version


@dataclass(frozen=True, slots=True)
class PackageFile:
    """The packages of one file, and how many had no version to check."""

    packages: tuple[PackageRef, ...]
    unpinned: int = 0


Found = Iterator[tuple[str, str, int, bool]]

_VERSION = re.compile(r"^v?\d[\w.+!-]*$")
_LOWER_BOUND = re.compile(r"^\s*(?:\^|~>?|>=)?\s*v?(\d[\w.+-]*)\s*$")
_REQUIREMENT = re.compile(
    r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*(?:(===?)\s*([A-Za-z0-9.!+_-]+))?"
)


def normalize_python(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _line_of(lines: list[str], pattern: str) -> int:
    compiled = re.compile(pattern)
    return next((number for number, line in enumerate(lines, 1) if compiled.search(line)), 1)


def _requirements(text: str) -> Found:
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith(("#", "-")):
            continue
        match = _REQUIREMENT.match(line)
        if match:
            version = match.group(3) or ""
            yield normalize_python(match.group(1)), version, number, True


def _pyproject(text: str) -> Found:
    document = tomllib.loads(text)
    lines = text.splitlines()
    project = document.get("project") or {}
    wanted = [*(project.get("dependencies") or [])]
    for group in (project.get("optional-dependencies") or {}).values():
        wanted.extend(group)
    for group in (document.get("dependency-groups") or {}).values():
        wanted.extend(item for item in group if isinstance(item, str))
    for item in wanted:
        match = _REQUIREMENT.match(item)
        if match:
            line = _line_of(lines, rf"[\"']\s*{re.escape(match.group(1))}(?![\w.-])")
            yield normalize_python(match.group(1)), match.group(3) or "", line, True
    poetry = (document.get("tool") or {}).get("poetry") or {}
    tables = [poetry.get("dependencies"), poetry.get("dev-dependencies")]
    tables += [group.get("dependencies") for group in (poetry.get("group") or {}).values()]
    for table in tables:
        for name, value in (table or {}).items():
            if name.lower() == "python":
                continue
            asked = value.get("version", "") if isinstance(value, dict) else value
            bound = _LOWER_BOUND.match(asked.removeprefix("==")) if isinstance(asked, str) else None
            line = _line_of(lines, rf"^\s*[\"']?{re.escape(name)}[\"']?\s*=")
            exact = isinstance(asked, str) and asked.startswith("==")
            yield normalize_python(name), bound.group(1) if bound else "", line, exact


def _package_json(text: str) -> Found:
    document = json.loads(text)
    lines = text.splitlines()
    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        for name, asked in (document.get(section) or {}).items():
            if not isinstance(asked, str):
                continue
            line = _line_of(lines, rf'"{re.escape(name)}"\s*:\s*"{re.escape(asked)}"')
            bound = _LOWER_BOUND.match(asked)
            yield name, bound.group(1) if bound else "", line, asked[:1].isdigit()


def _package_lock(text: str) -> Found:
    document = json.loads(text)
    at: dict[str, int] = {}
    for number, line in enumerate(text.splitlines(), 1):
        match = re.match(r'\s*"([^"]+)"\s*:\s*\{', line)
        if match:
            at.setdefault(match.group(1), number)
    packages = document.get("packages")
    if isinstance(packages, dict):
        for location, entry in packages.items():
            if "node_modules/" not in location or entry.get("link"):
                continue
            name = entry.get("name") or location.rpartition("node_modules/")[2]
            yield name, str(entry.get("version") or ""), at.get(location, 1), True
        return
    pending = [document.get("dependencies") or {}]
    while pending:
        for name, entry in pending.pop().items():
            yield name, str(entry.get("version") or ""), at.get(name, 1), True
            if isinstance(entry.get("dependencies"), dict):
                pending.append(entry["dependencies"])


def _yarn_lock(text: str) -> Found:
    name = None
    for number, line in enumerate(text.splitlines(), 1):
        header = re.match(r'^"?(@?[^@"\s]+)@([^",]*).*:\s*$', line)
        if header:
            alias = re.match(r"npm:(@?[^@]+)@", header.group(2))
            name = alias.group(1) if alias else header.group(1)
            start = number
            if header.group(2).startswith(("workspace:", "file:", "link:", "portal:")):
                name = None
            continue
        version = re.match(r'^\s+version:?\s+"?([^"\s]+)"?', line)
        if version and name:
            yield name, version.group(1), start, True
            name = None


def _pnpm_lock(text: str) -> Found:
    inside = False
    for number, line in enumerate(text.splitlines(), 1):
        if re.match(r"^\S", line):
            inside = line.startswith("packages:")
        elif inside:
            match = re.match(r"^  ['\"]?/?(@?[^@'\"\s(]+?)[@/](\d[^('\":_\s]*)[^:]*:\s*$", line)
            if match:
                yield match.group(1), match.group(2), number, True


def _bun_lock(text: str) -> Found:
    for number, line in enumerate(text.splitlines(), 1):
        match = re.match(r'^\s+"[^"]+":\s*\["(@?[^@"]+)@([^"]+)"', line)
        if match and match.group(2)[:1].isdigit():
            yield match.group(1), match.group(2), number, True


def _toml_lock(text: str) -> Iterator[tuple[str, str, int, str]]:
    """``[[package]]`` blocks of Cargo.lock, poetry.lock and uv.lock."""
    block: dict[str, str] = {}
    start = 0
    inside = False
    for number, line in enumerate([*text.splitlines(), "[end]"], 1):
        if line.startswith("["):
            if inside and block.get("name") and block.get("version"):
                yield block["name"], block["version"], start, block.get("source", "")
            inside = line.strip() == "[[package]]"
            block, start = {}, number
        elif inside:
            match = re.match(r'^(name|version|source)\s*=\s*(?:"([^"]*)"|(.*))', line)
            if match:
                block[match.group(1)] = match.group(2) or match.group(3) or ""


def _cargo_lock(text: str) -> Found:
    for name, version, line, source in _toml_lock(text):
        if source:  # Without a source it is a crate of this repository.
            yield name, version, line, True


def _python_lock(text: str) -> Found:
    for name, version, line, source in _toml_lock(text):
        if not re.search(r"\b(?:editable|virtual|directory)\b", source):
            yield normalize_python(name), version, line, True


def _pipfile_lock(text: str) -> Found:
    document = json.loads(text)
    lines = text.splitlines()
    for section in ("default", "develop"):
        for name, entry in (document.get(section) or {}).items():
            version = str(entry.get("version") or "").removeprefix("==")
            line = _line_of(lines, rf'"{re.escape(name)}"\s*:')
            yield normalize_python(name), version, line, True


def _go_mod(text: str) -> Found:
    for number, line in enumerate(text.splitlines(), 1):
        match = re.match(r"^\s*(?:require\s+)?([\w.-]+\.[\w-]+/\S+)\s+v(\d\S*)\s*(?://.*)?$", line)
        if match:
            yield match.group(1), match.group(2).removesuffix("+incompatible"), number, True


def _gemfile_lock(text: str) -> Found:
    inside = False
    for number, line in enumerate(text.splitlines(), 1):
        if re.match(r"^\S", line):
            inside = line.strip() == "GEM"
        elif inside:
            match = re.match(r"^ {4}([\w.-]+) \((\d[^\s)-]*)", line)
            if match:
                yield match.group(1), match.group(2), number, True


def _composer_lock(text: str) -> Found:
    document = json.loads(text)
    lines = text.splitlines()
    for section in ("packages", "packages-dev"):
        for entry in document.get(section) or []:
            name = str(entry.get("name") or "")
            line = _line_of(lines, rf'"name"\s*:\s*"{re.escape(name)}"')
            yield name, str(entry.get("version") or "").removeprefix("v"), line, True


def _pom(text: str) -> Found:
    for block in re.finditer(r"<dependency>(.*?)</dependency>", text, re.DOTALL):
        found = {
            tag: match.group(1)
            for tag in ("groupId", "artifactId", "version")
            if (match := re.search(rf"<{tag}>\s*([^<\s]+)\s*</{tag}>", block.group(1)))
        }
        if "groupId" in found and "artifactId" in found:
            line = text.count("\n", 0, block.start()) + 1
            name = f"{found['groupId']}:{found['artifactId']}"
            yield name, found.get("version", ""), line, True


Parser = Callable[[str], Found]

LOCKFILES: dict[str, tuple[str, Parser]] = {
    "package-lock.json": (NPM, _package_lock),
    "npm-shrinkwrap.json": (NPM, _package_lock),
    "yarn.lock": (NPM, _yarn_lock),
    "pnpm-lock.yaml": (NPM, _pnpm_lock),
    "bun.lock": (NPM, _bun_lock),
    "poetry.lock": (PYPI, _python_lock),
    "uv.lock": (PYPI, _python_lock),
    "pipfile.lock": (PYPI, _pipfile_lock),
    "cargo.lock": (CRATES, _cargo_lock),
    "go.mod": (GO, _go_mod),
    "gemfile.lock": (RUBYGEMS, _gemfile_lock),
    "composer.lock": (PACKAGIST, _composer_lock),
}
MANIFESTS: dict[str, tuple[str, Parser]] = {
    "package.json": (NPM, _package_json),
    "pyproject.toml": (PYPI, _pyproject),
    "pom.xml": (MAVEN, _pom),
}
PACKAGE_FILES = ("requirements*.txt", *MANIFESTS, *LOCKFILES)


def _name(path: str) -> str:
    return PurePosixPath(path).name.lower()


def is_lockfile(path: str) -> bool:
    return _name(path) in LOCKFILES


def _parser(path: str) -> tuple[str, Parser] | None:
    name = _name(path)
    if name.startswith("requirements") and name.endswith(".txt"):
        return PYPI, _requirements
    return LOCKFILES.get(name) or MANIFESTS.get(name)


def read_packages(path: str, text: str) -> PackageFile | None:
    """The packages of a file. ``None`` when it lists none or cannot be parsed."""
    known = _parser(path)
    if known is None:
        return None
    ecosystem, parser = known
    packages: dict[tuple[str, str], PackageRef] = {}
    unpinned = 0
    try:
        for name, version, line, exact in parser(text):
            if not _VERSION.match(version) or not name or len(name) > 214:
                unpinned += 1
                continue
            packages.setdefault(
                (name, version), PackageRef(ecosystem, name, version, path, line, exact)
            )
    except (ValueError, AttributeError, TypeError, RecursionError):
        # Broken or unusual file. The caller reports it as not checked.
        return PackageFile((), unpinned=-1)
    return PackageFile(tuple(packages.values()), unpinned)


def without_locked_manifests(files: Iterable[tuple[str, PackageFile]]) -> list[PackageFile]:
    """Leave out manifests whose folder, or a folder above it, has a lockfile."""
    listed = list(files)
    locked = {
        (PurePosixPath(path).parent, LOCKFILES[_name(path)][0])
        for path, _ in listed
        if is_lockfile(path)
    }
    kept = []
    for path, content in listed:
        manifest = MANIFESTS.get(_name(path))
        folder = PurePosixPath(path).parent
        if manifest and any((place, manifest[0]) in locked for place in (folder, *folder.parents)):
            continue
        kept.append(content)
    return kept
