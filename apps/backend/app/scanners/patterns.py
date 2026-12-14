"""Insecure-code pattern scanning."""

from __future__ import annotations

from collections.abc import Iterable

from app.scanners.redaction import build_snippet
from app.scanners.rules import PATTERN_RULES, PatternRule
from app.scanners.types import Finding, build_finding


def scan_for_patterns(
    relative_path: str,
    text: str,
    rules: Iterable[PatternRule] = PATTERN_RULES,
) -> list[Finding]:
    findings: list[Finding] = []
    seen: set[tuple[str, int, int]] = set()

    for pattern_rule in rules:
        rule = pattern_rule.rule
        if not rule.applies_to(relative_path):
            continue
        for match in pattern_rule.pattern.finditer(text):
            line_number = text.count("\n", 0, match.start()) + 1
            line_start = text.rfind("\n", 0, match.start()) + 1
            line_end = text.find("\n", match.start())
            if line_end == -1:
                line_end = len(text)
            line = text[line_start:line_end]
            if pattern_rule.exclude and pattern_rule.exclude in line:
                continue
            column = match.start() - line_start + 1
            key = (rule.id, line_number, column)
            if key in seen:
                continue
            seen.add(key)
            findings.append(
                build_finding(
                    rule,
                    relative_path,
                    line_number,
                    column,
                    build_snippet(line),
                    end_line=line_number,
                    end_column=column + max(len(match.group(0)) - 1, 0),
                )
            )

    return findings
