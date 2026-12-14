"""Path containment policy.

A scan target must resolve inside one of the configured scan roots. Resolving
first defeats ``..`` traversal and symlinks that point outside the root.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

from app.core.errors import ScanTargetError


def _normalized(path: Path) -> str:
    return os.path.normcase(os.path.abspath(str(path)))


def is_within(candidate: Path, root: Path) -> bool:
    child = _normalized(candidate)
    parent = _normalized(root)
    return child == parent or child.startswith(parent + os.sep)


def scan_target_key(resolved: Path) -> str:
    """Stable key for duplicate-scan detection on this host."""
    return _normalized(resolved)[:512]


def resolve_scan_target(target: str, allowed_roots: Sequence[Path]) -> Path:
    raw = target.strip()
    if not raw:
        raise ScanTargetError("A scan target is required.")
    if "\x00" in raw:
        raise ScanTargetError("Scan target contains an invalid character.")
    if len(raw) > 1024:
        raise ScanTargetError("Scan target is too long.")

    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        candidate = Path.cwd() / candidate

    try:
        resolved = candidate.resolve(strict=False)
    except OSError as exc:  # pragma: no cover - platform specific
        raise ScanTargetError("Scan target could not be resolved.") from exc

    if not any(is_within(resolved, root) for root in allowed_roots):
        raise ScanTargetError(
            "Target is outside the configured scan roots.",
            details={"allowedRoots": [str(root) for root in allowed_roots]},
        )

    if not resolved.exists():
        raise ScanTargetError("Target does not exist.")
    if not (resolved.is_dir() or resolved.is_file()):
        raise ScanTargetError("Target must be a regular file or directory.")
    return resolved
