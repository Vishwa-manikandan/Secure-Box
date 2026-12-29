"""Secret detection over text files.

Matches are checked with a Shannon-entropy threshold and a placeholder filter
to keep false positives low. The raw value never leaves this module.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable

from app.scanners.redaction import build_snippet
from app.scanners.rules import SECRET_RULES, SecretRule
from app.scanners.types import Finding, build_finding

PLACEHOLDER_HINTS = (
    "changeme",
    "change_me",
    "example",
    "placeholder",
    "dummy",
    "sample",
    "your_",
    "your-",
    "xxxx",
    "****",
    "todo",
    "fixme",
    "redacted",
    "${",
    "{{",
    "<",
    ">",
    "process.env",
    "os.environ",
)


def shannon_entropy(value: str) -> float:
    if not value:
        return 0.0
    counts = Counter(value)
    length = len(value)
    return -sum((count / length) * math.log2(count / length) for count in counts.values())


def is_placeholder(value: str) -> bool:
    lowered = value.lower()
    return any(hint in lowered for hint in PLACEHOLDER_HINTS)


def is_env_file(relative_path: str) -> bool:
    """True for ``.env`` and ``.env.production``, but not for templates such as ``.env.example``."""
    name = relative_path.rsplit("/", 1)[-1].lower()
    return (name == ".env" or name.startswith(".env.")) and not name.endswith(
        (".example", ".sample", ".template", ".dist")
    )


def _line_bounds(text: str, offset: int) -> tuple[int, int, int]:
    """Return (line_number, line_start, line_end) for an offset in text."""
    line_number = text.count("\n", 0, offset) + 1
    line_start = text.rfind("\n", 0, offset) + 1
    line_end = text.find("\n", offset)
    if line_end == -1:
        line_end = len(text)
    return line_number, line_start, line_end


def scan_for_secrets(
    relative_path: str,
    text: str,
    rules: Iterable[SecretRule] = SECRET_RULES,
) -> list[Finding]:
    findings: list[Finding] = []
    flagged_lines: set[int] = set()

    # Specific rules first so the generic rule does not duplicate them.
    env_file = is_env_file(relative_path)
    for secret_rule in rules:
        if secret_rule.env_files_only and not env_file:
            continue
        for match in secret_rule.pattern.finditer(text):
            raw = match.group(secret_rule.group)
            if not raw:
                continue
            if secret_rule.min_entropy and (
                shannon_entropy(raw) < secret_rule.min_entropy or is_placeholder(raw)
            ):
                continue
            line_number, line_start, line_end = _line_bounds(text, match.start(secret_rule.group))
            if line_number in flagged_lines and secret_rule.group == 1:
                continue
            line = text[line_start:line_end]
            snippet = build_snippet(line, raw)
            column = match.start(secret_rule.group) - line_start + 1
            findings.append(
                build_finding(
                    secret_rule.rule,
                    relative_path,
                    line_number,
                    column,
                    snippet,
                    confidence=secret_rule.confidence,
                    end_line=line_number,
                    end_column=column + max(len(raw) - 1, 0),
                )
            )
            flagged_lines.add(line_number)

    return findings
