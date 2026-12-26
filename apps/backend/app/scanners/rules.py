"""Rule catalog.

Rules are data, not code paths: every detection is a declarative regex with a
severity, CWE and remediation so the catalog can be reviewed and exported.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.scanners.confidential import ALL_CONFIDENTIAL_RULES
from app.scanners.dependencies import dependency_rules
from app.scanners.types import Rule, Severity


@dataclass(frozen=True, slots=True)
class SecretRule:
    rule: Rule
    pattern: re.Pattern[str]
    group: int = 0
    min_entropy: float = 0.0
    confidence: int = 95
    # Only for ``.env`` files, where values are usually written without quotes.
    env_files_only: bool = False


@dataclass(frozen=True, slots=True)
class PatternRule:
    rule: Rule
    pattern: re.Pattern[str]
    exclude: str | None = None


SECRET_RULES: tuple[SecretRule, ...] = (
    SecretRule(
        rule=Rule(
            id="SECRET-AWS-ACCESS-KEY",
            title="AWS access key ID",
            severity=Severity.CRITICAL,
            category="secret",
            description="An AWS access key identifier is committed in the repository.",
            remediation=(
                "Revoke the key in IAM, purge it from history and load it from a secret store."
            ),
            cwe="CWE-798",
        ),
        pattern=re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ),
    SecretRule(
        rule=Rule(
            id="SECRET-AWS-SECRET-KEY",
            title="AWS secret access key",
            severity=Severity.CRITICAL,
            category="secret",
            description=(
                "A value assigned to an AWS secret access key looks like a live credential."
            ),
            remediation=(
                "Rotate the key immediately and move it to an environment or secret manager."
            ),
            cwe="CWE-798",
        ),
        pattern=re.compile(
            r"(?i)aws_?secret_?access_?key\s*[:=]\s*['\"]?([A-Za-z0-9/+=]{40})['\"]?"
        ),
        group=1,
        min_entropy=3.0,
    ),
    SecretRule(
        rule=Rule(
            id="SECRET-GITHUB-TOKEN",
            title="GitHub token",
            severity=Severity.CRITICAL,
            category="secret",
            description="A GitHub personal access or app token is present in the repository.",
            remediation="Revoke the token in GitHub settings and use short-lived, scoped tokens.",
            cwe="CWE-798",
        ),
        pattern=re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,255}|github_pat_[A-Za-z0-9_]{50,})\b"),
    ),
    SecretRule(
        rule=Rule(
            id="SECRET-PRIVATE-KEY",
            title="Private key material",
            severity=Severity.CRITICAL,
            category="secret",
            description="A PEM private key block is committed in the repository.",
            remediation=(
                "Rotate the key pair, remove the key from history and store it in a secret manager."
            ),
            cwe="CWE-321",
        ),
        pattern=re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----"),
    ),
    SecretRule(
        rule=Rule(
            id="SECRET-OPENAI-KEY",
            title="OpenAI-style API key",
            severity=Severity.CRITICAL,
            category="secret",
            description="A bearer token with the OpenAI key prefix is present.",
            remediation="Revoke the key, purge it from history and load it from the environment.",
            cwe="CWE-798",
        ),
        pattern=re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}\b"),
    ),
    SecretRule(
        rule=Rule(
            id="SECRET-STRIPE-KEY",
            title="Stripe secret key",
            severity=Severity.CRITICAL,
            category="secret",
            description="A Stripe secret key is committed in the repository.",
            remediation="Roll the key in the Stripe dashboard and use environment variables.",
            cwe="CWE-798",
        ),
        pattern=re.compile(r"\b[sr]k_(?:live|test)_[0-9A-Za-z]{20,}\b"),
    ),
    SecretRule(
        rule=Rule(
            id="SECRET-SLACK-TOKEN",
            title="Slack token",
            severity=Severity.HIGH,
            category="secret",
            description="A Slack API token is present in the repository.",
            remediation="Revoke the token in the Slack app settings and rotate it.",
            cwe="CWE-798",
        ),
        pattern=re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b"),
    ),
    SecretRule(
        rule=Rule(
            id="SECRET-GOOGLE-API-KEY",
            title="Google API key",
            severity=Severity.HIGH,
            category="secret",
            description="A Google API key is committed in the repository.",
            remediation="Restrict and rotate the key in Google Cloud Console.",
            cwe="CWE-798",
        ),
        pattern=re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    ),
    SecretRule(
        rule=Rule(
            id="SECRET-JWT",
            title="JSON Web Token",
            severity=Severity.HIGH,
            category="secret",
            description="A signed JWT is embedded in the repository.",
            remediation=(
                "Invalidate the token, remove it from history and issue short-lived tokens."
            ),
            cwe="CWE-798",
        ),
        pattern=re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    ),
    SecretRule(
        rule=Rule(
            id="SECRET-GENERIC-CREDENTIAL",
            title="Hardcoded credential",
            severity=Severity.HIGH,
            category="secret",
            description=("A password, token or API key has a high-entropy literal value."),
            remediation=(
                "Move the value to an environment variable or secret manager and rotate it."
            ),
            cwe="CWE-798",
        ),
        pattern=re.compile(
            r"(?i)(?:api[_-]?key|secret|token|password|passwd|pwd)\s*[:=]\s*"
            r"['\"]([^'\"\r\n]{12,})['\"]"
        ),
        group=1,
        min_entropy=3.0,
        confidence=65,
    ),
    SecretRule(
        rule=Rule(
            id="SECRET-DATABASE-URL",
            title="Database password in a URL",
            severity=Severity.HIGH,
            category="secret",
            description="A database connection URL contains the password.",
            remediation=(
                "Change the database password and load the URL from an environment variable."
            ),
            cwe="CWE-798",
        ),
        # Default passwords of local databases are left out.
        pattern=re.compile(
            r"(?i)\b(?:postgres(?:ql)?|mysql|mariadb|mongodb|rediss?|amqps?)(?:\+\w{1,20})?://"
            r"[^\s:/@'\"]{0,128}:"
            r"(?!(?:postgres|password|passwd|pass|secret|root|admin|guest|test)@)"
            r"([^\s:/@'\"${}<>]{1,256})@[^\s/'\"]"
        ),
        group=1,
        min_entropy=1.5,
        confidence=85,
    ),
    SecretRule(
        rule=Rule(
            id="SECRET-ENV-FILE",
            title="Credential in an .env file",
            severity=Severity.HIGH,
            category="secret",
            description="An .env file with a password, token or key is part of the project.",
            remediation=(
                "Replace the value, remove the file from history and add it to .gitignore."
            ),
            cwe="CWE-798",
        ),
        pattern=re.compile(
            r"(?im)^[ \t]*(?:export[ \t]+)?\w{0,60}(?:secret|token|password|passwd|pwd|key)\w{0,60}"
            r"[ \t]*=[ \t]*['\"]?([^\s'\"#]{8,512})"
        ),
        group=1,
        min_entropy=2.5,
        confidence=70,
        env_files_only=True,
    ),
)

PY = ("*.py",)
JS = ("*.js", "*.jsx", "*.ts", "*.tsx", "*.mjs", "*.cjs")
WEB = ("*.js", "*.jsx", "*.ts", "*.tsx", "*.mjs", "*.cjs", "*.html")


PATTERN_RULES: tuple[PatternRule, ...] = (
    PatternRule(
        rule=Rule(
            id="SEC-PY-001",
            title="Dynamic code execution with eval()",
            severity=Severity.HIGH,
            category="insecure_code",
            description="eval() executes arbitrary Python expressions from its input.",
            remediation="Replace eval() with explicit parsing or a lookup table.",
            cwe="CWE-95",
            file_globs=PY,
        ),
        pattern=re.compile(r"(?<![\w.])eval\s*\("),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-PY-002",
            title="Dynamic code execution with exec()",
            severity=Severity.HIGH,
            category="insecure_code",
            description="exec() runs arbitrary Python statements.",
            remediation="Avoid exec(); model the allowed behaviour explicitly.",
            cwe="CWE-95",
            file_globs=PY,
        ),
        pattern=re.compile(r"(?<![\w.])exec\s*\("),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-PY-003",
            title="Shell command via os.system()",
            severity=Severity.HIGH,
            category="insecure_code",
            description="os.system() passes its argument to the system shell.",
            remediation="Use subprocess with an argument list and shell=False.",
            cwe="CWE-78",
            file_globs=PY,
        ),
        pattern=re.compile(r"\bos\.system\s*\("),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-PY-004",
            title="subprocess called with shell=True",
            severity=Severity.HIGH,
            category="insecure_code",
            description="shell=True enables shell injection when arguments are interpolated.",
            remediation="Pass an argument list and keep shell=False.",
            cwe="CWE-78",
            file_globs=PY,
        ),
        pattern=re.compile(r"\bshell\s*=\s*True\b"),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-PY-005",
            title="Unsafe deserialization with pickle",
            severity=Severity.HIGH,
            category="insecure_code",
            description="Unpickling untrusted data can execute arbitrary code.",
            remediation="Use JSON or another data-only format for untrusted input.",
            cwe="CWE-502",
            file_globs=PY,
        ),
        pattern=re.compile(r"\bpickle\.loads?\s*\("),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-PY-006",
            title="yaml.load without SafeLoader",
            severity=Severity.MEDIUM,
            category="insecure_code",
            description="yaml.load can construct arbitrary Python objects.",
            remediation="Use yaml.safe_load() or pass Loader=yaml.SafeLoader.",
            cwe="CWE-502",
            file_globs=PY,
        ),
        pattern=re.compile(r"\byaml\.load\s*\("),
        exclude="SafeLoader",
    ),
    PatternRule(
        rule=Rule(
            id="SEC-PY-007",
            title="TLS certificate verification disabled",
            severity=Severity.MEDIUM,
            category="insecure_code",
            description="verify=False disables certificate validation and enables interception.",
            remediation="Remove verify=False and trust the system certificate store.",
            cwe="CWE-295",
            file_globs=PY,
        ),
        pattern=re.compile(r"\bverify\s*=\s*False\b"),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-PY-008",
            title="Weak cryptographic hash",
            severity=Severity.LOW,
            category="insecure_code",
            description="MD5 and SHA-1 are not collision resistant.",
            remediation="Use SHA-256 or stronger for security-sensitive hashing.",
            cwe="CWE-327",
            file_globs=PY,
        ),
        pattern=re.compile(r"\bhashlib\.(?:md5|sha1)\s*\("),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-PY-009",
            title="SQL query built by string formatting",
            severity=Severity.MEDIUM,
            category="insecure_code",
            description="Formatting values into SQL enables SQL injection.",
            remediation="Use bound parameters in the database driver.",
            cwe="CWE-89",
            file_globs=PY,
        ),
        pattern=re.compile(r"\bexecute\s*\(\s*(?:f[\"']|[^)\n]*\.format\s*\()"),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-PY-010",
            title="Insecure temporary file creation",
            severity=Severity.LOW,
            category="insecure_code",
            description="tempfile.mktemp() is racy and can be hijacked.",
            remediation="Use tempfile.NamedTemporaryFile() or mkstemp().",
            cwe="CWE-377",
            file_globs=PY,
        ),
        pattern=re.compile(r"\btempfile\.mktemp\s*\("),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-JS-001",
            title="Dynamic code execution with eval()",
            severity=Severity.HIGH,
            category="insecure_code",
            description="eval() executes arbitrary JavaScript from its input.",
            remediation="Parse data explicitly and avoid evaluating strings as code.",
            cwe="CWE-95",
            file_globs=JS,
        ),
        pattern=re.compile(r"(?<![\w.])eval\s*\("),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-JS-002",
            title="Dynamic function construction",
            severity=Severity.HIGH,
            category="insecure_code",
            description="new Function() compiles strings into executable code.",
            remediation="Use a data-driven dispatch table instead of generated code.",
            cwe="CWE-95",
            file_globs=JS,
        ),
        pattern=re.compile(r"\bnew\s+Function\s*\("),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-JS-003",
            title="Shell command via child_process",
            severity=Severity.HIGH,
            category="insecure_code",
            description="child_process.exec passes input through a shell.",
            remediation="Use execFile or spawn with an argument array.",
            cwe="CWE-78",
            file_globs=JS,
        ),
        pattern=re.compile(r"\bchild_process\.(?:exec|execSync)\s*\("),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-JS-004",
            title="Unsanitised HTML injection",
            severity=Severity.MEDIUM,
            category="insecure_code",
            description="dangerouslySetInnerHTML can introduce cross-site scripting.",
            remediation="Render text nodes or sanitise HTML with a vetted library.",
            cwe="CWE-79",
            file_globs=JS,
        ),
        pattern=re.compile(r"\bdangerouslySetInnerHTML\b"),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-JS-005",
            title="DOM innerHTML assignment",
            severity=Severity.MEDIUM,
            category="insecure_code",
            description="Assigning untrusted input to innerHTML enables cross-site scripting.",
            remediation="Use textContent or sanitise the HTML first.",
            cwe="CWE-79",
            file_globs=WEB,
        ),
        pattern=re.compile(r"\.innerHTML\s*="),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-JS-006",
            title="document.write injection",
            severity=Severity.MEDIUM,
            category="insecure_code",
            description="document.write can inject markup into the page.",
            remediation="Build DOM nodes and append them instead.",
            cwe="CWE-79",
            file_globs=WEB,
        ),
        pattern=re.compile(r"\bdocument\.write\s*\("),
    ),
    PatternRule(
        rule=Rule(
            id="SEC-GEN-001",
            title="TLS certificate validation disabled (Node.js)",
            severity=Severity.MEDIUM,
            category="insecure_code",
            description="rejectUnauthorized: false disables TLS certificate checks.",
            remediation="Remove the override and trust the system certificate store.",
            cwe="CWE-295",
            file_globs=JS,
        ),
        pattern=re.compile(r"\brejectUnauthorized\s*:\s*false\b"),
    ),
)


ALL_RULES: tuple[Rule, ...] = (
    tuple(rule.rule for rule in SECRET_RULES)
    + tuple(rule.rule for rule in PATTERN_RULES)
    + ALL_CONFIDENTIAL_RULES
    + dependency_rules()
)


def rule_catalog() -> list[dict[str, object]]:
    return [rule.catalog_entry() for rule in ALL_RULES]
