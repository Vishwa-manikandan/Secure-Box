"""Redaction helpers shared by scanners.

Raw secrets are never persisted, returned or logged. Snippets keep the shape of
the line with the matched value replaced.
"""

from __future__ import annotations

MAX_SNIPPET = 240


def redact_value(text: str, value: str) -> str:
    if not value:
        return text
    return text.replace(value, "[REDACTED]")


def build_snippet(line: str, secret: str | None = None) -> str:
    snippet = line.strip()
    if secret:
        snippet = redact_value(snippet, secret)
    if len(snippet) > MAX_SNIPPET:
        snippet = snippet[: MAX_SNIPPET - 1] + "…"
    return snippet
