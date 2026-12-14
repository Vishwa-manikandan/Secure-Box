"""Isolated workspace copy, safe path checks and atomic patch application."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from app.core.errors import RemediationError
from app.core.paths import is_within
from app.remediation.planner import FileChange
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


def apply_changes(repo: Path, changes: tuple[FileChange, ...]) -> None:
    """Write updated files, refusing to overwrite content that changed."""
    for change in changes:
        target = resolve_in_workspace(repo, change.path)
        if not target.is_file():
            raise RemediationError(f"Patch target was not found: {change.path}")
        current = target.read_text(encoding="utf-8", errors="replace")
        if current != change.original:
            raise RemediationError(f"File changed after the patch was proposed: {change.path}")
        _write_atomic(target, change.updated)


def restore_changes(repo: Path, changes: tuple[FileChange, ...]) -> None:
    for change in changes:
        target = resolve_in_workspace(repo, change.path)
        target.parent.mkdir(parents=True, exist_ok=True)
        _write_atomic(target, change.original)


def _write_atomic(target: Path, content: str) -> None:
    temporary = target.with_name(f".{target.name}.securebox-tmp")
    temporary.write_text(content, encoding="utf-8")
    os.replace(temporary, target)
