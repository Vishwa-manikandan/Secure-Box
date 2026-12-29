"""Application configuration.

All configuration is sourced from the environment (optionally a local ``.env``)
and validated with Pydantic. Nothing here is secret at import time except
``SECUREBOX_SECRET_KEY`` and ``SECUREBOX_GITHUB_CREDENTIALS_KEY``, which are
wrapped in ``SecretStr`` so they cannot leak through logs or error pages.
"""

from __future__ import annotations

import re
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import urlparse

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


def _split_list(value: Any) -> Any:
    """Accept JSON arrays or comma-separated strings for list settings."""
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return []
        if raw.startswith("["):
            return value  # let pydantic-settings parse JSON
        return [part.strip() for part in raw.split(",") if part.strip()]
    return value


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SECUREBOX_",
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Securebox API"
    version: str = "0.1.0"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"

    # Browser origins allowed to call the API. Never "*" in production.
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )

    # Filesystem roots a scan may read. Anything outside is rejected, so a
    # caller cannot use the API to read arbitrary host files.
    scan_roots: Annotated[list[Path], NoDecode] = Field(default_factory=lambda: [Path(".")])
    # Scanning folders of the server itself is for single-user installs only:
    # any signed-in user can read findings from every path in scan_roots.
    local_scan_enabled: bool = False

    max_file_bytes: int = Field(default=1_048_576, ge=1024)
    max_files: int = Field(default=5_000, ge=1)
    max_scan_seconds: float = Field(default=120.0, gt=0)
    max_findings: int = Field(default=5_000, ge=1)
    max_skipped_entries: int = Field(default=200, ge=0)
    max_inventory_entries: int = Field(default=5_000, ge=0)
    scan_worker_threads: int = Field(default=2, ge=1, le=16)

    database_url: str = "sqlite+pysqlite:///./securebox.db"

    # Signs access tokens. Required in production. Locally a random key is
    # generated at startup when this is unset.
    secret_key: SecretStr | None = None

    # Accounts. Every data route requires a signed-in user.
    registration_enabled: bool = True
    # Path of the auth routes as the browser sees them (behind the Next.js
    # proxy). The refresh cookie is scoped to it.
    auth_cookie_path: str = "/api/securebox/auth"
    login_max_failures: int = Field(default=10, ge=1)
    login_window_seconds: float = Field(default=900.0, gt=0)
    app_origin: str = "http://localhost:3000"
    access_token_ttl_seconds: int = Field(default=900, ge=60, le=86_400)
    refresh_token_ttl_seconds: int = Field(default=604_800, ge=900, le=31_536_000)
    csrf_token_ttl_seconds: int = Field(default=604_800, ge=60, le=31_536_000)
    cookie_secure: bool | None = None
    password_min_length: int = Field(default=12, ge=8, le=1024)
    jwt_issuer: str = Field(default="securebox", min_length=1, max_length=255)
    jwt_audience: str = Field(default="securebox-web", min_length=1, max_length=255)

    # GitHub repository import. Public repositories work without any key. The
    # credentials key encrypts personal tokens that users add for private ones.
    # github_token is a server-wide token used only to raise GitHub's rate
    # limit; it never grants access to private repositories.
    github_enabled: bool = True
    github_credentials_key: SecretStr | None = None
    github_token: SecretStr | None = None
    github_api_base: str = "https://api.github.com"
    github_timeout_seconds: float = Field(default=60.0, gt=0, le=600)
    projects_root: Path = Path("./.securebox/projects")
    max_repository_bytes: int = Field(default=209_715_200, ge=1024)
    max_repository_files: int = Field(default=20_000, ge=1)
    max_upload_bytes: int = Field(default=52_428_800, ge=1024)
    workspace_root: Path = Path("./.securebox/workspaces")
    max_workspace_bytes: int = Field(default=104_857_600, ge=1024)
    max_workspace_files: int = Field(default=10_000, ge=1)

    # Looks up package names and versions in the public OSV database.
    package_check_enabled: bool = True
    osv_api_base: str = "https://api.osv.dev"

    # Email for confirming addresses and resetting passwords. Off without a host.
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65_535)
    smtp_security: Literal["starttls", "tls", "none"] = "starttls"
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    mail_from: str | None = None

    # Optional list of accounts in a Google Sheet. The key is the JSON of a
    # Google service account, or the path of the file that holds it.
    google_sheet_id: str | None = None
    google_sheet_tab: str = Field(default="Users", min_length=1, max_length=100)
    google_service_account: SecretStr | None = None
    google_sheet_interval_seconds: float = Field(default=60.0, ge=10, le=86_400)

    # Optional AI explanation for remediations. The engine works without it and
    # falls back to deterministic rule explanations.
    ai_enabled: bool = False
    ai_api_key: SecretStr | None = None
    ai_base_url: str = "https://ark.cn-beijing.volces.com/api/v3"
    ai_model: str = ""
    ai_timeout_seconds: float = Field(default=20.0, gt=0, le=120)

    # Optional verification command, run in the isolated workspace with
    # shell=False. Empty means verification is the rescan only.
    remediation_test_command: Annotated[list[str], NoDecode] = Field(default_factory=list)
    remediation_test_timeout_seconds: float = Field(default=120.0, gt=0, le=3600)

    @field_validator("cors_origins", "scan_roots", "remediation_test_command", mode="before")
    @classmethod
    def _parse_lists(cls, value: Any) -> Any:
        return _split_list(value)

    @field_validator("google_sheet_id")
    @classmethod
    def _sheet_id_from_link(cls, value: str | None) -> str | None:
        """Accept the address of the sheet as well as its bare ID."""
        raw = (value or "").strip()
        if "://" in raw:
            raw = urlparse(raw).path.partition("/spreadsheets/d/")[2].partition("/")[0]
        if raw and not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", raw):
            raise ValueError("google_sheet_id must be the ID or the link of a Google Sheet")
        if value and value.strip() and not raw:
            raise ValueError("google_sheet_id must be the ID or the link of a Google Sheet")
        return raw or None

    @field_validator("google_service_account")
    @classmethod
    def _empty_account_is_unset(cls, value: SecretStr | None) -> SecretStr | None:
        return value if value is not None and value.get_secret_value().strip() else None

    @field_validator(
        "smtp_host",
        "smtp_username",
        "smtp_password",
        "mail_from",
        "secret_key",
        "github_credentials_key",
        "github_token",
        mode="before",
    )
    @classmethod
    def _empty_is_unset(cls, value: Any) -> Any:
        """Compose passes a variable that was not filled in as an empty string."""
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("app_origin")
    @classmethod
    def _validate_app_origin(cls, value: str) -> str:
        parsed = urlparse(value)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("app_origin must be an http(s) origin without a path")
        return f"{parsed.scheme}://{parsed.netloc}"

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, value: str) -> str:
        allowed = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}
        upper = value.upper()
        if upper not in allowed:
            raise ValueError(f"log_level must be one of {sorted(allowed)}")
        return upper

    @model_validator(mode="after")
    def _production_guards(self) -> Settings:
        if "*" in self.cors_origins:
            raise ValueError("cors_origins cannot contain '*'")
        if self.refresh_token_ttl_seconds <= self.access_token_ttl_seconds:
            raise ValueError("refresh_token_ttl_seconds must exceed access_token_ttl_seconds")
        if self.ai_enabled and (self.ai_api_key is None or not self.ai_model):
            raise ValueError("ai_api_key and ai_model must be set when ai_enabled is true")
        if (self.google_sheet_id is None) != (self.google_service_account is None):
            raise ValueError("set both google_sheet_id and google_service_account, or neither")
        if self.smtp_host and not self.mail_from:
            raise ValueError("mail_from must be set when smtp_host is set")
        if bool(self.smtp_username) != (self.smtp_password is not None):
            raise ValueError("set both smtp_username and smtp_password, or neither")
        if self.smtp_username and self.smtp_security == "none" and self.is_production:
            raise ValueError("smtp_security must be starttls or tls when a password is used")
        if self.github_credentials_key is not None:
            try:
                Fernet(self.github_credentials_key.get_secret_value().encode("utf-8"))
            except (TypeError, ValueError) as exc:
                raise ValueError("github_credentials_key must be a valid Fernet key") from exc

        if self.environment == "production":
            if self.debug:
                raise ValueError("debug must be disabled in production")
            if self.secret_key is None or len(self.secret_key.get_secret_value()) < 32:
                raise ValueError(
                    "SECUREBOX_SECRET_KEY must be set to at least 32 characters in production"
                )
            if self.database_url.startswith("sqlite"):
                raise ValueError(
                    "production requires a PostgreSQL database_url; SQLite is for local use"
                )
            if self.local_scan_enabled:
                raise ValueError("local_scan_enabled must be false in production")
            if self.remediation_test_command:
                raise ValueError(
                    "remediation_test_command would execute uploaded code and is not "
                    "allowed in production"
                )
            if self.cookie_secure is False:
                raise ValueError("cookie_secure must be true in production")
            self.cookie_secure = True
            if urlparse(self.app_origin).scheme != "https":
                raise ValueError("app_origin must use HTTPS in production")
            github_api = urlparse(self.github_api_base)
            if github_api.scheme != "https" or not github_api.hostname:
                raise ValueError("github_api_base must be an HTTPS URL in production")
            if self.access_token_ttl_seconds > 900:
                raise ValueError("access_token_ttl_seconds must not exceed 900 in production")
            if self.refresh_token_ttl_seconds > 604_800:
                raise ValueError("refresh_token_ttl_seconds must not exceed 604800 in production")
            if self.csrf_token_ttl_seconds > 604_800:
                raise ValueError("csrf_token_ttl_seconds must not exceed 604800 in production")
            if self.password_min_length < 12:
                raise ValueError("password_min_length must be at least 12 in production")
            if urlparse(self.osv_api_base).scheme != "https":
                raise ValueError("osv_api_base must use HTTPS in production")
            if self.ai_enabled and urlparse(self.ai_base_url).scheme != "https":
                raise ValueError("ai_base_url must use HTTPS in production")
        else:
            if self.cookie_secure is None:
                self.cookie_secure = False
            if self.secret_key is None:
                self.secret_key = SecretStr(secrets.token_urlsafe(48))

        return self

    @property
    def resolved_scan_roots(self) -> list[Path]:
        return [path.expanduser().resolve(strict=False) for path in self.scan_roots]

    @property
    def resolved_projects_root(self) -> Path:
        return self.projects_root.expanduser().resolve(strict=False)

    @property
    def resolved_workspace_root(self) -> Path:
        return self.workspace_root.expanduser().resolve(strict=False)

    @property
    def email_enabled(self) -> bool:
        return self.smtp_host is not None

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings object (cached)."""
    return Settings()
