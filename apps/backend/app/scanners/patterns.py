"""Insecure-code pattern scanning."""

from __future__ import annotations

import io
import tokenize
from collections.abc import Iterable

from app.scanners.redaction import build_snippet
from app.scanners.rules import PATTERN_RULES, PatternRule
from app.scanners.types import Finding, build_finding


def _python_comments(text: str) -> dict[int, int]:
    """Map each line that has a comment to the column where the comment starts."""
    comments: dict[int, int] = {}
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.COMMENT:
                comments[token.start[0]] = token.start[1]
    except (tokenize.TokenError, SyntaxError):
        # Unreadable source: report everything rather than hide a finding.
        return {}
    return comments


def _is_line_comment(line: str) -> bool:
    """True for a JavaScript line that is only a comment.

    Lines that could end a block comment or sit in a template string are not
    trusted, because code can follow there.
    """
    return line.lstrip().startswith("//") and not any(mark in line for mark in ("*/", "`", "${"))


def scan_for_patterns(
    relative_path: str,
    text: str,
    rules: Iterable[PatternRule] = PATTERN_RULES,
) -> list[Finding]:
    findings: list[Finding] = []
    seen: set[tuple[str, int, int]] = set()
    is_python = relative_path.lower().endswith((".py", ".pyi"))
    comments: dict[int, int] | None = None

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
            if is_python:
                if comments is None:
                    comments = _python_comments(text)
                if column > comments.get(line_number, len(line)):
                    continue
            elif _is_line_comment(line):
                continue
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
