"""Isolated workspace copy, safe path checks and atomic patch application."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from app.core.errors import RemediationError
from app.core.paths import is_within
from app.remediation.planner import FileChange, text_digest
from app.scanners.discovery import IGNORED_DIRECTORIES


def prepare_workspace(
    source: Path,
    workspace_root: Path,
    workspace_id: str,
    *,
    max_files: int,
    max_bytes: int,
) -> Path:
    """Copy the scan target into a fresh workspace and return its repo path."""
    root = (workspace_root / workspace_id).resolve()
    if not is_within(root, workspace_root.resolve(strict=False)):
        raise RemediationError("Workspace path is outside the configured workspace root.")
    if root.exists():
        shutil.rmtree(root)
    repo = root / "repo"
    repo.mkdir(parents=True)

    if source.is_file():
        size = source.stat().st_size
        if size > max_bytes:
            raise RemediationError("Target file is larger than the workspace limit.")
        shutil.copy2(source, repo / source.name)
        return repo

    copied = 0
    total = 0
    for dirpath, dirnames, filenames in os.walk(source, followlinks=False):
        current = Path(dirpath)
        dirnames[:] = sorted(
            name
            for name in dirnames
            if name not in IGNORED_DIRECTORIES and not (current / name).is_symlink()
        )
        for name in sorted(filenames):
            src = current / name
            if src.is_symlink():
                continue
            copied += 1
            total += src.stat().st_size
            if copied > max_files:
                raise RemediationError(
                    f"Workspace copy exceeds {max_files} files; use a smaller target."
                )
            if total > max_bytes:
                raise RemediationError(
                    f"Workspace copy exceeds {max_bytes} bytes; use a smaller target."
                )
            destination = repo / src.relative_to(source)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, destination)
    return repo


def resolve_in_workspace(repo: Path, relative_path: str) -> Path:
    repo_root = repo.resolve()
    candidate = (repo_root / relative_path).resolve()
    if candidate == repo_root or not is_within(candidate, repo_root):
        raise RemediationError("Patch path escapes the isolated workspace.")
    if candidate.is_symlink():
        raise RemediationError("Patch path is a symbolic link.")
    return candidate


def read_source(path: Path) -> str:
    """Read text so that writing it back reproduces the same bytes."""
    with path.open(encoding="utf-8", errors="surrogateescape", newline="") as handle:
        return handle.read()


def _backup_path(repo: Path, change: FileChange) -> Path:
    return resolve_in_workspace(repo.parent / "original", change.path)


def apply_changes(repo: Path, changes: tuple[FileChange, ...]) -> None:
    """Write updated files, refusing to touch content that changed since the proposal."""
    for change in changes:
        target = resolve_in_workspace(repo, change.path)
        if not target.is_file():
            raise RemediationError(f"Patch target was not found: {change.path}")
        text = read_source(target)
        lines = text.splitlines(keepends=True)
        if (
            text_digest(text) != change.digest
            or not 1 <= change.line <= len(lines)
            or lines[change.line - 1] != change.before
        ):
            raise RemediationError(f"File changed after the patch was proposed: {change.path}")
        backup = _backup_path(repo, change)
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup)
        lines[change.line - 1] = change.after
        _write_atomic(target, "".join(lines))


def restore_changes(repo: Path, changes: tuple[FileChange, ...]) -> None:
    """Put back the exact original file kept next to the workspace copy."""
    for change in changes:
        backup = _backup_path(repo, change)
        if not backup.is_file():
            continue
        target = resolve_in_workspace(repo, change.path)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.securebox-tmp")
        shutil.copy2(backup, temporary)
        os.replace(temporary, target)


def _write_atomic(target: Path, content: str) -> None:
    temporary = target.with_name(f".{target.name}.securebox-tmp")
    with temporary.open("w", encoding="utf-8", errors="surrogateescape", newline="") as handle:
        handle.write(content)
    shutil.copymode(target, temporary)
    os.replace(temporary, target)
