"""Deterministic, non-executing repository discovery.

Only files are read as bytes; nothing from the scanned repository is imported,
executed or parsed as code with side effects.
"""

from __future__ import annotations

import os
from pathlib import Path

from app.scanners.packages import is_lockfile
from app.scanners.types import Coverage, FileEntry

IGNORED_DIRECTORIES = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".idea",
        ".vscode",
        ".next",
        ".nuxt",
        ".turbo",
        ".cache",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
        ".securebox",
        ".venv",
        "venv",
        "env",
        ".env.d",
        "__pycache__",
        "node_modules",
        "bower_components",
        "dist",
        "build",
        "coverage",
        "htmlcov",
        "target",
        "vendor",
        ".eggs",
        "site-packages",
    }
)

BINARY_SNIFF_BYTES = 8192
# Lockfiles of large projects are bigger than any source file.
MAX_LOCKFILE_BYTES = 25 * 1024 * 1024

LANGUAGE_BY_SUFFIX: dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".vue": "vue",
    ".java": "java",
    ".kt": "kotlin",
    ".go": "go",
    ".rb": "ruby",
    ".php": "php",
    ".cs": "csharp",
    ".rs": "rust",
    ".c": "c",
    ".h": "c",
    ".cc": "cpp",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".swift": "swift",
    ".scala": "scala",
    ".sh": "shell",
    ".bash": "shell",
    ".ps1": "powershell",
    ".sql": "sql",
    ".html": "html",
    ".htm": "html",
    ".css": "css",
    ".scss": "css",
    ".json": "json",
    ".jsonl": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".ini": "config",
    ".cfg": "config",
    ".conf": "config",
    ".md": "markdown",
    ".txt": "text",
    ".xml": "xml",
    ".gradle": "groovy",
    ".tf": "terraform",
    ".tfvars": "terraform",
    ".env": "dotenv",
    ".pem": "certificate",
    ".key": "key",
    ".p12": "certificate",
    ".pfx": "certificate",
    ".jks": "certificate",
}

LANGUAGE_BY_NAME: dict[str, str] = {
    "dockerfile": "dockerfile",
    "makefile": "makefile",
    "gemfile": "ruby",
    "go.mod": "go",
    "cargo.toml": "rust",
    "package.json": "json",
    "package-lock.json": "json",
}


def detect_language(relative_path: str) -> str:
    name = Path(relative_path).name
    lowered = name.lower()
    if lowered in LANGUAGE_BY_NAME:
        return LANGUAGE_BY_NAME[lowered]
    if lowered.startswith("requirements") and lowered.endswith(".txt"):
        return "python-manifest"
    if lowered.startswith(".env"):
        return "dotenv"
    return LANGUAGE_BY_SUFFIX.get(Path(lowered).suffix, "text")


def is_binary(path: Path) -> bool:
    try:
        with path.open("rb") as handle:
            chunk = handle.read(BINARY_SNIFF_BYTES)
    except OSError:
        return False  # let the analyzer report it as unreadable
    return b"\x00" in chunk


def discover_files(
    root: Path,
    *,
    max_file_bytes: int,
    max_files: int,
    max_skip_samples: int = 200,
) -> tuple[list[FileEntry], Coverage]:
    """Enumerate scannable files under ``root`` with complete skip accounting."""
    coverage = Coverage(max_skip_samples=max_skip_samples)

    if root.is_file():
        coverage.files_discovered = 1
        size = root.stat().st_size
        relative = root.name
        if size > max_file_bytes:
            coverage.record_skip(relative, "too_large", size)
            coverage.note("Target file exceeds the maximum file size.")
        elif is_binary(root):
            coverage.record_skip(relative, "binary", size)
            coverage.note("Target file appears to be binary.")
        else:
            return [
                FileEntry(
                    path=root, relative=relative, size=size, language=detect_language(relative)
                )
            ], coverage
        return [], coverage

    entries: list[FileEntry] = []
    reached_limit = False

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        current = Path(dirpath)
        kept_dirs: list[str] = []
        for name in sorted(dirnames):
            child = current / name
            relative = child.relative_to(root).as_posix()
            if name in IGNORED_DIRECTORIES:
                if len(coverage.ignored_directories) < 100:
                    coverage.ignored_directories.append(relative)
                continue
            if child.is_symlink():
                coverage.record_skip(relative, "symlink_directory")
                continue
            kept_dirs.append(name)
        dirnames[:] = kept_dirs

        for name in sorted(filenames):
            if len(entries) >= max_files:
                reached_limit = True
                break
            path = current / name
            relative = path.relative_to(root).as_posix()
            coverage.files_discovered += 1
            if path.is_symlink():
                coverage.record_skip(relative, "symlink")
                continue
            try:
                size = path.stat().st_size
            except OSError:
                coverage.record_skip(relative, "unreadable")
                continue
            limit = MAX_LOCKFILE_BYTES if is_lockfile(name) else max_file_bytes
            if size > max(limit, max_file_bytes):
                coverage.record_skip(relative, "too_large", size)
                continue
            if is_binary(path):
                coverage.record_skip(relative, "binary", size)
                continue
            entries.append(
                FileEntry(
                    path=path,
                    relative=relative,
                    size=size,
                    language=detect_language(relative),
                )
            )

        if reached_limit:
            break

    if reached_limit:
        coverage.truncated = True
        coverage.note(f"File limit of {max_files} reached; remaining files were not discovered.")

    return entries, coverage
