"""Account and GitHub connection API schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.accounts import normalize_email


class _EmailModel(BaseModel):
    email: str = Field(min_length=3, max_length=150)

    @field_validator("email")
    @classmethod
    def _normalize(cls, value: str) -> str:
        return normalize_email(value)


class RegisterRequest(_EmailModel):
    display_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=4096)

    @field_validator("display_name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        name = " ".join(value.split())
        if not name:
            raise ValueError("Enter your name.")
        return name


class LoginRequest(_EmailModel):
    password: str = Field(min_length=1, max_length=4096)


class ForgotPassword(_EmailModel):
    pass


class LinkToken(BaseModel):
    token: str = Field(min_length=20, max_length=128)


class PasswordReset(LinkToken):
    password: str = Field(min_length=1, max_length=4096)


class ProfileUpdate(BaseModel):
    display_name: str = Field(min_length=1, max_length=120)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=4096)
    new_password: str = Field(min_length=1, max_length=4096)


class AccountDeletion(BaseModel):
    password: str = Field(min_length=1, max_length=4096)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str | None
    display_name: str | None
    created_at: datetime
    email_verified_at: datetime | None = None


class AuthOptions(BaseModel):
    """What the sign-in and settings screens may offer on this server."""

    registration_enabled: bool
    password_min_length: int
    github_enabled: bool
    private_repositories: bool
    local_scan_enabled: bool
    max_upload_bytes: int
    email_enabled: bool = False
    package_check_enabled: bool = True
    # True when names, emails and activity counts are copied to a Google Sheet.
    accounts_in_google_sheet: bool = False


class GitHubTokenRequest(BaseModel):
    token: str = Field(min_length=10, max_length=512)


class GitHubConnectionOut(BaseModel):
    connected: bool
    login: str | None = None
    available: bool
