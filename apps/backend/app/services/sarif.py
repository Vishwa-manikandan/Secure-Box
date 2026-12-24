"""SARIF 2.1.0 export for GitHub Code Scanning.

Compatibility wrapper around the unified report generator.
"""

from __future__ import annotations

from typing import Any

from app.db.models import Scan
from app.services.reports import generate_sarif_report


def to_sarif(scan: Scan) -> dict[str, Any]:
    return generate_sarif_report(scan)
