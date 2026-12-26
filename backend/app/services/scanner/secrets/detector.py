import math
import re
from dataclasses import dataclass


@dataclass
class SecretFinding:
    rule_id: str
    severity: str
    confidence: float
    file_path: str
    line_number: int
    description: str
    evidence: str
    remediation: str


@dataclass(frozen=True)
class Rule:
    id: str
    # The secret itself is the group named "secret".
    pattern: re.Pattern[str]
    description: str
    remediation: str


NAMED_SECRET = r"(?:api[_-]?key|secret|token|password|passwd|auth)"


class SecretDetector:
    RULES = [
        Rule(
            "AWS_ACCESS_KEY",
            re.compile(r"\b(?P<secret>(?:AKIA|ASIA)[0-9A-Z]{16})\b"),
            "AWS access key",
            "Deactivate this key in AWS IAM, create a new one, and load it from the environment.",
        ),
        Rule(
            "AWS_SECRET_KEY",
            re.compile(r"(?i)aws[\w .-]{0,30}['\"]?\s*[:=]\s*['\"]?(?P<secret>[A-Za-z0-9/+]{40})(?![A-Za-z0-9/+=])"),
            "AWS secret key",
            "Deactivate the key pair in AWS IAM, create a new one, and load it from the environment.",
        ),
        Rule(
            "GITHUB_TOKEN",
            re.compile(r"\b(?P<secret>gh[pousr]_[A-Za-z0-9]{36,255}|github_pat_[A-Za-z0-9_]{22,255})"),
            "GitHub token",
            "Revoke this token in GitHub under Developer settings, then issue a new one.",
        ),
        Rule(
            "DATABASE_URL",
            re.compile(
                r"\b(?:postgres(?:ql)?|mysql|mongodb)(?:\+\w{1,20})?://[^\s:/@'\"]{1,128}:"
                r"(?P<secret>[^\s@'\"${}<>]{1,256})@[^\s/'\"]"
            ),
            "Database URL contains a password",
            "Change the database password and move the URL to an environment variable.",
        ),
        Rule(
            "JWT",
            re.compile(r"\b(?P<secret>eyJ[\w-]{10,2048}\.eyJ[\w-]{10,4096}\.[\w-]{10,1024})"),
            "Signed token (JWT)",
            "End the session this token belongs to and remove it from the code.",
        ),
    ]
    GENERIC = Rule(
        "GENERIC_API_KEY",
        re.compile(rf"(?i){NAMED_SECRET}[\w-]{{0,40}}['\"]?\s*[:=]\s*['\"](?P<secret>[\w-]{{16,512}})['\"]"),
        "Hardcoded key or password",
        "Replace this value at its provider, then load the new one from the environment.",
    )
    # Values in .env files are usually unquoted.
    ENV_FILE = Rule(
        "GENERIC_API_KEY",
        re.compile(rf"(?i)^\s*(?:export\s+)?\w{{0,60}}(?:{NAMED_SECRET}|_key)\w{{0,60}}\s*=\s*['\"]?(?P<secret>[^\s'\"#]{{8,512}})"),
        GENERIC.description,
        GENERIC.remediation,
    )
    ENTROPY_VALUE = re.compile(r"=\s*['\"]?(?P<secret>[A-Za-z0-9+/_-]{20,512}={0,2})['\"]?\s*[;,]?\s*(?:#.*|//.*)?$")
    PLACEHOLDER = re.compile(r"(?i)your[_-]|change[_-]?me|placeholder|example|generate[_-]a|x{6,}|\$\{")

    @staticmethod
    def mask(secret: str) -> str:
        """Show enough to recognise a long secret, and nothing of a short one."""
        return f"{secret[:4]}••••••••" if len(secret) >= 16 else "••••••••"

    @staticmethod
    def calculate_entropy(text: str) -> float:
        if not text:
            return 0.0
        probabilities = [text.count(c) / len(text) for c in set(text)]
        return -sum(p * math.log2(p) for p in probabilities)

    def analyze_line(self, line: str, line_num: int, file_path: str) -> list[SecretFinding]:
        line = line.rstrip("\r\n")

        def finding(rule: Rule, secret: str, severity: str = "CRITICAL", confidence: float = 0.9) -> SecretFinding:
            return SecretFinding(
                rule_id=rule.id,
                severity=severity,
                confidence=confidence,
                file_path=file_path,
                line_number=line_num,
                description=rule.description,
                evidence=self.mask(secret),
                remediation=rule.remediation,
            )

        findings = [
            finding(rule, match["secret"]) for rule in self.RULES for match in rule.pattern.finditer(line)
        ]
        if findings:
            # The broader checks below would report the same value again.
            return findings

        is_env_file = file_path.rsplit("/", 1)[-1].startswith(".env")
        for rule in (self.GENERIC, self.ENV_FILE) if is_env_file else (self.GENERIC,):
            match = rule.pattern.search(line)
            if match and not self.PLACEHOLDER.search(match["secret"]):
                return [finding(rule, match["secret"], "HIGH", 0.7)]

        match = self.ENTROPY_VALUE.search(line)
        if match:
            value = match["secret"]
            mixed = re.search(r"\d", value) and re.search(r"[A-Z]", value) and re.search(r"[a-z]", value)
            if mixed and not self.PLACEHOLDER.search(value) and self.calculate_entropy(value) > 4.3:
                rule = Rule(
                    "HIGH_ENTROPY_SECRET",
                    self.ENTROPY_VALUE,
                    "Random-looking value, possibly a secret",
                    "Check what this value is. If it is a secret, replace it and load it from the environment.",
                )
                return [finding(rule, value, "MEDIUM", 0.5)]
        return []
