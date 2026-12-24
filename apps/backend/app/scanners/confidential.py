"""Confidential-data detection: personal data, embedded credentials and files.

Findings never contain the raw personal value; the evidence is masked before it
leaves this module.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from app.scanners.redaction import build_snippet
from app.scanners.types import Finding, Rule, Severity, build_finding

CATEGORY = "confidential_data"


def _luhn(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char)
        if index % 2 == 1:
            value *= 2
            if value > 9:
                value -= 9
        total += value
    return total % 10 == 0


def is_valid_card_number(value: str) -> bool:
    digits = re.sub(r"\D", "", value)
    return 13 <= len(digits) <= 19 and _luhn(digits)


def is_valid_us_ssn(value: str) -> bool:
    parts = value.split("-")
    if len(parts) != 3:
        return False
    area, group, serial = parts
    return area not in {"000", "666"} and int(area) < 900 and group != "00" and serial != "0000"


def is_valid_iban(value: str) -> bool:
    compact = value.replace(" ", "").upper()
    if not 15 <= len(compact) <= 34 or not compact[:2].isalpha():
        return False
    rearranged = compact[4:] + compact[:4]
    digits = "".join(str(int(char, 36)) for char in rearranged)
    try:
        return int(digits) % 97 == 1
    except ValueError:
        return False


@dataclass(frozen=True, slots=True)
class ConfidentialRule:
    rule: Rule
    pattern: re.Pattern[str]
    validate: Callable[[str], bool] | None = None


CONFIDENTIAL_RULES: tuple[ConfidentialRule, ...] = (
    ConfidentialRule(
        rule=Rule(
            id="CONF-CREDIT-CARD",
            title="Payment card number",
            severity=Severity.HIGH,
            category=CATEGORY,
            description="A value with a valid card-number checksum is stored in the repository.",
            remediation=(
                "Remove the number from the repository, purge it from history and store "
                "payment data only in a compliant processor."
            ),
            cwe="CWE-359",
            confidence=80,
        ),
        pattern=re.compile(r"\b(?:\d[ -]?){12,18}\d\b"),
        validate=is_valid_card_number,
    ),
    ConfidentialRule(
        rule=Rule(
            id="CONF-US-SSN",
            title="US social security number",
            severity=Severity.HIGH,
            category=CATEGORY,
            description="A value in the US social security number format is present.",
            remediation=(
                "Remove the value from the repository, purge it from history and use a "
                "masked identifier instead."
            ),
            cwe="CWE-359",
            confidence=70,
        ),
        pattern=re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
        validate=is_valid_us_ssn,
    ),
    ConfidentialRule(
        rule=Rule(
            id="CONF-IBAN",
            title="Bank account number (IBAN)",
            severity=Severity.HIGH,
            category=CATEGORY,
            description="A value with a valid IBAN checksum is present in the repository.",
            remediation="Remove the account number and keep financial data outside the repository.",
            cwe="CWE-359",
            confidence=75,
        ),
        pattern=re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,30}\b"),
        validate=is_valid_iban,
    ),
    ConfidentialRule(
        rule=Rule(
            id="CONF-CONNECTION-STRING",
            title="Credential in a connection string",
            severity=Severity.CRITICAL,
            category=CATEGORY,
            description="A database or broker URL embeds a password in clear text.",
            remediation=(
                "Rotate the password, remove it from source and load the URL from the "
                "environment or a secret manager."
            ),
            cwe="CWE-798",
            confidence=90,
        ),
        pattern=re.compile(
            r"(?i)\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp|mssql)://"
            r"[^\s:@/]+:[^\s@/]{3,}@[^\s/]+"
        ),
    ),
)

PRIVATE_KEY_SUFFIXES = frozenset({".pem", ".key", ".p12", ".pfx", ".jks"})
PRIVATE_KEY_NAMES = frozenset({"id_rsa", "id_ecdsa", "id_ed25519", "id_dsa"})
ENV_FILE_EXEMPT = frozenset(
    {
        ".env.example",
        ".env.sample",
        ".env.template",
        ".env.test.example",
    }
)

FILE_RULES: tuple[Rule, ...] = (
    Rule(
        id="CONF-FILE-PRIVATE-KEY",
        title="Private key or certificate file committed",
        severity=Severity.HIGH,
        category=CATEGORY,
        description="A private key or certificate store is stored inside the repository.",
        remediation="Remove the file, rotate the key material and load it from a secret manager.",
        cwe="CWE-312",
        confidence=85,
    ),
    Rule(
        id="CONF-FILE-ENV",
        title="Environment file committed",
        severity=Severity.MEDIUM,
        category=CATEGORY,
        description="A dotenv file is stored inside the repository and may hold live settings.",
        remediation="Keep .env files out of the repository and commit only an example file.",
        cwe="CWE-312",
        confidence=70,
    ),
)

ALL_CONFIDENTIAL_RULES: tuple[Rule, ...] = (
    tuple(rule.rule for rule in CONFIDENTIAL_RULES) + FILE_RULES
)


def _line_bounds(text: str, offset: int) -> tuple[int, int, int]:
    line_number = text.count("\n", 0, offset) + 1
    line_start = text.rfind("\n", 0, offset) + 1
    line_end = text.find("\n", offset)
    if line_end == -1:
        line_end = len(text)
    return line_number, line_start, line_end


def scan_for_confidential(relative_path: str, text: str) -> list[Finding]:
    findings: list[Finding] = []
    for confidential_rule in CONFIDENTIAL_RULES:
        for match in confidential_rule.pattern.finditer(text):
            raw = match.group(0)
            if confidential_rule.validate is not None and not confidential_rule.validate(raw):
                continue
            line_number, line_start, line_end = _line_bounds(text, match.start())
            line = text[line_start:line_end]
            column = match.start() - line_start + 1
            findings.append(
                build_finding(
                    confidential_rule.rule,
                    relative_path,
                    line_number,
                    column,
                    build_snippet(line, raw),
                    confidence=confidential_rule.rule.confidence,
                    end_line=line_number,
                    end_column=column + max(len(raw) - 1, 0),
                )
            )
    return findings


def scan_file_sensitivity(relative_path: str) -> list[Finding]:
    """Flag sensitive file types without needing to read their content."""
    name = Path(relative_path).name.lower()
    findings: list[Finding] = []
    if Path(name).suffix in PRIVATE_KEY_SUFFIXES or name in PRIVATE_KEY_NAMES:
        findings.append(
            build_finding(FILE_RULES[0], relative_path, 1, 1, f"Sensitive file: {name}")
        )
    if name == ".env" or (name.startswith(".env.") and name not in ENV_FILE_EXEMPT):
        findings.append(
            build_finding(FILE_RULES[1], relative_path, 1, 1, f"Environment file: {name}")
        )
    return findings
