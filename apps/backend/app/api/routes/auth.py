"""Account routes: register, sign in, refresh, sign out and profile."""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from sqlalchemy import select

from app.api.deps import (
    PrincipalDep,
    SessionDep,
    SettingsDep,
    UserDep,
    require_csrf,
    require_same_origin,
)
from app.core.auth import (
    IssuedSession,
    create_auth_session,
    revoke_session,
    rotate_refresh_token,
)
from app.core.config import Settings
from app.core.errors import (
    AuthenticationRequiredError,
    EmailDisabledError,
    InvalidCredentialsError,
    RegistrationDisabledError,
    TooManyAttemptsError,
)
from app.core.security import COOKIE_REFRESH, apply_auth_cookies, clear_auth_cookies
from app.db.models import User
from app.schemas.account import (
    AccountDeletion,
    AuthOptions,
    ForgotPassword,
    LinkToken,
    LoginRequest,
    PasswordChange,
    PasswordReset,
    ProfileUpdate,
    RegisterRequest,
    UserOut,
)
from app.services.account_links import AccountLinks
from app.services.accounts import AccountService, LoginThrottle
from app.services.mailer import Mailer
from app.services.projects import ProjectService

router = APIRouter(prefix="/auth", tags=["auth"])


async def _throttle(request: Request) -> LoginThrottle:
    return cast(LoginThrottle, request.app.state.login_throttle)


ThrottleDep = Annotated[LoginThrottle, Depends(_throttle)]


async def _optional_mailer(request: Request) -> Mailer | None:
    return cast("Mailer | None", request.app.state.mailer)


OptionalMailerDep = Annotated[Mailer | None, Depends(_optional_mailer)]


async def _mailer(mailer: OptionalMailerDep) -> Mailer:
    if mailer is None:
        raise EmailDisabledError("This server does not send email. Ask the person who runs it.")
    return mailer


MailerDep = Annotated[Mailer, Depends(_mailer)]


def _set_cookies(response: Response, settings: Settings, issued: IssuedSession) -> None:
    apply_auth_cookies(
        response,
        settings,
        access_token=issued.access_token,
        refresh_token=issued.refresh_token,
        csrf_token=issued.csrf_token,
    )


@router.get("/options", response_model=AuthOptions)
def options(settings: SettingsDep) -> AuthOptions:
    return AuthOptions(
        registration_enabled=settings.registration_enabled,
        password_min_length=settings.password_min_length,
        github_enabled=settings.github_enabled,
        private_repositories=settings.github_credentials_key is not None,
        local_scan_enabled=settings.local_scan_enabled,
        max_upload_bytes=settings.max_upload_bytes,
        email_enabled=settings.email_enabled,
        package_check_enabled=settings.package_check_enabled,
        accounts_in_google_sheet=settings.google_sheet_id is not None,
    )


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_same_origin)],
)
def register(
    payload: RegisterRequest,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    mailer: OptionalMailerDep,
) -> User:
    if not settings.registration_enabled:
        raise RegistrationDisabledError("New accounts are closed on this server.")
    user = AccountService(session, settings).register(
        payload.email, payload.display_name, payload.password
    )
    issued = create_auth_session(session, user.id, settings)
    session.commit()
    if mailer is not None:
        AccountLinks(session, settings).send(user, "verify", mailer)
    _set_cookies(response, settings, issued)
    return user


@router.post("/email/send", status_code=status.HTTP_202_ACCEPTED)
def send_confirmation(
    user: UserDep, session: SessionDep, settings: SettingsDep, mailer: MailerDep
) -> dict[str, bool]:
    if user.email_verified_at is None and not AccountLinks(session, settings).send(
        user, "verify", mailer
    ):
        raise TooManyAttemptsError("Several emails are on their way already. Try again in an hour.")
    return {"accepted": True}


@router.post("/email/verify", dependencies=[Depends(require_same_origin)])
def verify_email(payload: LinkToken, session: SessionDep, settings: SettingsDep) -> dict[str, bool]:
    AccountLinks(session, settings).verify(payload.token)
    return {"verified": True}


@router.post(
    "/password/forgot",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_same_origin)],
)
def forgot_password(
    payload: ForgotPassword, session: SessionDep, settings: SettingsDep, mailer: MailerDep
) -> dict[str, bool]:
    """The answer is the same whether or not the address has an account."""
    user = session.scalar(select(User).where(User.email == payload.email))
    if user is not None and user.is_active:
        AccountLinks(session, settings).send(user, "reset", mailer)
    return {"accepted": True}


@router.post(
    "/password/reset",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_same_origin)],
)
def reset_password(
    payload: PasswordReset,
    session: SessionDep,
    settings: SettingsDep,
    throttle: ThrottleDep,
) -> Response:
    user = AccountLinks(session, settings).reset(payload.token, payload.password)
    if user.email:
        throttle.reset(user.email)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_auth_cookies(response, settings)
    return response


@router.post("/login", response_model=UserOut, dependencies=[Depends(require_same_origin)])
def login(
    payload: LoginRequest,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    throttle: ThrottleDep,
) -> User:
    throttle.check(payload.email)
    try:
        user = AccountService(session, settings).authenticate(payload.email, payload.password)
    except InvalidCredentialsError:
        throttle.record_failure(payload.email)
        raise
    throttle.reset(payload.email)
    issued = create_auth_session(session, user.id, settings)
    session.commit()
    _set_cookies(response, settings, issued)
    return user


@router.post("/refresh", response_model=UserOut, dependencies=[Depends(require_csrf)])
def refresh(
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    sb_refresh: Annotated[str | None, Cookie(alias=COOKIE_REFRESH)] = None,
) -> User:
    if not sb_refresh:
        raise AuthenticationRequiredError("Sign in to continue.")
    issued = rotate_refresh_token(session, sb_refresh, settings)
    user = session.get(User, issued.session.user_id)
    if user is None or not user.is_active:
        raise AuthenticationRequiredError("Sign in to continue.")
    session.commit()
    _set_cookies(response, settings, issued)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(principal: PrincipalDep, session: SessionDep, settings: SettingsDep) -> Response:
    revoke_session(session, principal.session_id, commit=True)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_auth_cookies(response, settings)
    return response


@router.get("/me", response_model=UserOut)
def me(user: UserDep) -> User:
    return user


@router.patch("/me", response_model=UserOut)
def update_profile(payload: ProfileUpdate, user: UserDep, session: SessionDep) -> User:
    name = " ".join(payload.display_name.split())
    if name:
        user.display_name = name
        session.commit()
    return user


@router.post("/password", response_model=UserOut)
def change_password(
    payload: PasswordChange,
    response: Response,
    user: UserDep,
    session: SessionDep,
    settings: SettingsDep,
    throttle: ThrottleDep,
) -> User:
    accounts = AccountService(session, settings)
    _confirm_password(accounts, throttle, user, payload.current_password)
    accounts.set_password(user, payload.new_password)
    # Other devices are signed out; this one gets a fresh session.
    issued = create_auth_session(session, user.id, settings)
    session.commit()
    _set_cookies(response, settings, issued)
    return user


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    payload: AccountDeletion,
    user: UserDep,
    session: SessionDep,
    settings: SettingsDep,
    throttle: ThrottleDep,
) -> Response:
    """Delete the account with every repository copy, scan and fix it owns."""
    _confirm_password(AccountService(session, settings), throttle, user, payload.password)
    ProjectService(session, settings, owner_id=user.id).delete_all()
    session.delete(user)
    session.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_auth_cookies(response, settings)
    return response


def _confirm_password(
    accounts: AccountService, throttle: LoginThrottle, user: User, password: str
) -> None:
    key = f"confirm:{user.id}"
    throttle.check(key)
    try:
        accounts.require_password(user, password)
    except InvalidCredentialsError:
        throttle.record_failure(key)
        raise
    throttle.reset(key)
