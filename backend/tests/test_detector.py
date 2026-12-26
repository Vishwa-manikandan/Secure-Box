import pytest

from app.services.scanner.secrets.detector import SecretDetector

# Assembled at runtime so that this file does not itself look like a leak.
AWS_KEY = "AKIA" + "Q7ZK2M9X4B6T8W1P"
RANDOM = "q8Zr3Kp" + "X0vLw7Tn" + "B5yHc2Mf" + "J9dGs"


def rules(line, path="src/app.py"):
    return [f.rule_id for f in SecretDetector().analyze_line(line, 1, path)]


@pytest.mark.parametrize("line, rule", [
    (f'key = "{AWS_KEY}"', "AWS_ACCESS_KEY"),
    ("aws_secret_access_key = " + "aB3/" * 10, "AWS_SECRET_KEY"),
    ('t = "ghp' + "_" + "a1B2" * 9 + '"', "GITHUB_TOKEN"),
    ("postgresql://admin:" + "hunter2" + "@db.internal/shop", "DATABASE_URL"),
    ("postgresql+asyncpg://admin:" + "hunter2" + "@db.internal/shop", "DATABASE_URL"),
    ('api_key = "' + "abcd1234" * 3 + '"', "GENERIC_API_KEY"),
    ('"password": "' + "abcd1234" * 3 + '"', "GENERIC_API_KEY"),
    (f'value = "{RANDOM}"', "HIGH_ENTROPY_SECRET"),
])
def test_finds_secrets_once(line, rule):
    assert rules(line) == [rule]


@pytest.mark.parametrize("line", [
    "const result = await fetchThings(userId, { limit: 20, sort: 'Name' })",
    "commit = '" + "3f2a9c1b" * 5 + "'",
    'api_key = "your_openai_api_key_here"',
    "url = f'postgres://{user}:{password}@{host}/db'",
    "token = os.environ['SERVICE_ACCESS_TOKEN']",
])
def test_ignores_ordinary_code(line):
    assert rules(line) == []


def test_unquoted_values_count_only_in_env_files():
    line = "SMTP_PASSWORD=" + "correct-horse"
    assert rules(line, "deploy/.env") == ["GENERIC_API_KEY"]
    assert rules(line, "notes.txt") == []


def test_evidence_does_not_reveal_the_secret():
    [long] = SecretDetector().analyze_line(AWS_KEY, 1, "a")
    [short] = SecretDetector().analyze_line("mysql://root:" + "hunter2" + "@db/x", 1, "a")
    assert long.evidence.startswith("AKIA") and AWS_KEY[4:] not in long.evidence
    assert "h" not in short.evidence
