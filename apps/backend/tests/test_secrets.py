from __future__ import annotations

import pytest

from app.scanners.secrets import is_placeholder, scan_for_secrets, shannon_entropy


@pytest.mark.parametrize(
    ("text", "rule_id"),
    [
        ("key = 'AKIAIOSFODNN7EXAMPLE'", "SECRET-AWS-ACCESS-KEY"),
        ("token = 'ghp_" + "a" * 36 + "'", "SECRET-GITHUB-TOKEN"),
        ("-----BEGIN RSA PRIVATE KEY-----", "SECRET-PRIVATE-KEY"),
        ("STRIPE = 'sk_live_" + "a" * 24 + "'", "SECRET-STRIPE-KEY"),
        ("SLACK = 'xoxb-1234567890-abcdefghij'", "SECRET-SLACK-TOKEN"),
        ("GOOGLE = 'AIza" + "a" * 35 + "'", "SECRET-GOOGLE-API-KEY"),
        ("OPENAI = 'sk-proj-" + "a" * 40 + "'", "SECRET-OPENAI-KEY"),
        (
            "jwt = 'eyJhbGciOiJIUzI1NiJ9."
            "eyJzdWIiOiIxMjM0NTY3ODkwIn0."
            "dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U'",
            "SECRET-JWT",
        ),
    ],
)
def test_secret_rules_detect_known_prefixes(text: str, rule_id: str) -> None:
    findings = scan_for_secrets("config.py", text)
    assert rule_id in {finding.rule_id for finding in findings}


def test_secret_snippet_is_redacted() -> None:
    findings = scan_for_secrets("app.py", "aws = 'AKIAIOSFODNN7EXAMPLE'\n")
    assert findings
    assert "AKIAIOSFODNN7EXAMPLE" not in findings[0].snippet
    assert "[REDACTED]" in findings[0].snippet


def test_generic_credential_requires_entropy() -> None:
    weak = scan_for_secrets("settings.py", "password = 'aaaaaaaaaaaaaaaa'\n")
    assert "SECRET-GENERIC-CREDENTIAL" not in {finding.rule_id for finding in weak}

    strong = scan_for_secrets("settings.py", "password = 'Zx9!kLm2#Qp7Rt4v'\n")
    assert "SECRET-GENERIC-CREDENTIAL" in {finding.rule_id for finding in strong}


def test_placeholders_are_ignored() -> None:
    text = "api_key = 'changeme-changeme-changeme'\n"
    assert scan_for_secrets("settings.py", text) == []
    assert is_placeholder("YOUR_API_KEY_HERE")
    assert not is_placeholder("Zx9!kLm2#Qp7Rt4v")


def test_entropy_of_random_value_exceeds_repeated_value() -> None:
    assert shannon_entropy("Zx9!kLm2#Qp7Rt4v") > shannon_entropy("aaaaaaaaaaaaaaaa")


def test_secret_line_numbers_are_reported() -> None:
    text = "first\nsecond\nkey = 'AKIAIOSFODNN7EXAMPLE'\n"
    findings = scan_for_secrets("app.py", text)
    assert findings[0].line == 3


def test_every_credential_in_a_file_is_reported() -> None:
    text = "api_key = 'Zx9!kLm2#Qp7Rt4v'\nsafe = 1\npassword = 'v4tR7pQ#2mLk!9xZ'\n"
    assert [finding.line for finding in scan_for_secrets("settings.py", text)] == [1, 3]


@pytest.mark.parametrize("scheme", ["postgresql", "postgresql+asyncpg", "mysql", "mongodb+srv"])
def test_database_password_in_a_url_is_found_and_redacted(scheme: str) -> None:
    findings = scan_for_secrets("db.py", f"URL = '{scheme}://admin:hunter2pw@db.internal/shop'\n")
    assert [finding.rule_id for finding in findings] == ["SECRET-DATABASE-URL"]
    assert "hunter2pw" not in findings[0].snippet


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://localhost/shop",
        "postgresql://postgres:postgres@localhost/shop",
        "postgresql://admin:${DB_PASSWORD}@db.internal/shop",
        "postgresql://admin:<password>@db.internal/shop",
        "https://example.org:443/@someone",
    ],
)
def test_database_url_without_a_real_password_is_ignored(url: str) -> None:
    assert scan_for_secrets("db.py", f"URL = '{url}'\n") == []


def test_unquoted_values_count_only_in_env_files() -> None:
    text = "# mail\nSMTP_PASSWORD=correct-horse9\nexport API_TOKEN=q8Zr3KpX0vLw7TnB\nDEBUG=true\n"
    findings = scan_for_secrets("deploy/.env.production", text)
    assert [(finding.rule_id, finding.line) for finding in findings] == [
        ("SECRET-ENV-FILE", 2),
        ("SECRET-ENV-FILE", 3),
    ]
    assert "correct-horse9" not in findings[0].snippet
    assert scan_for_secrets(".env.example", text) == []
    assert scan_for_secrets("notes.txt", text) == []


def test_env_placeholders_and_empty_values_are_ignored() -> None:
    text = "API_KEY=\nSECRET_KEY=changeme-please\nTOKEN=${CI_TOKEN_VALUE}\nOTHER=plainvalue1\n"
    assert scan_for_secrets(".env", text) == []
