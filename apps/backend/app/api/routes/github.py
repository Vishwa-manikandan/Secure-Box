"""Connect a personal GitHub token, used to import private repositories."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response, status
from sqlalchemy import delete, select

from app.api.deps import SessionDep, SettingsDep, UserDep
from app.core.errors import GitHubDisabledError
from app.core.security import encrypt_github_token
from app.db.models import GitHubIntegration
from app.schemas.account import GitHubConnectionOut, GitHubTokenRequest
from app.services.github_import import GitHubClient

router = APIRouter(prefix="/github", tags=["github"])


@router.get("/connection", response_model=GitHubConnectionOut)
def get_connection(
    user: UserDep, session: SessionDep, settings: SettingsDep
) -> GitHubConnectionOut:
    row = session.scalar(select(GitHubIntegration).where(GitHubIntegration.owner_id == user.id))
    return GitHubConnectionOut(
        connected=row is not None,
        login=row.github_user_login if row is not None else None,
        available=settings.github_enabled and settings.github_credentials_key is not None,
    )


@router.put("/connection", response_model=GitHubConnectionOut)
def connect(
    payload: GitHubTokenRequest,
    request: Request,
    user: UserDep,
    session: SessionDep,
    settings: SettingsDep,
) -> GitHubConnectionOut:
    """Check the token with GitHub, then store it encrypted. It is never returned."""
    if not settings.github_enabled or settings.github_credentials_key is None:
        raise GitHubDisabledError("Private repositories are not set up on this server.")
    token = payload.token.strip()
    transport = getattr(request.app.state, "github_transport", None)
    with GitHubClient(settings, user_token=token, transport=transport) as client:
        login = client.viewer_login()
    session.execute(delete(GitHubIntegration).where(GitHubIntegration.owner_id == user.id))
    session.add(
        GitHubIntegration(
            owner_id=user.id,
            github_user_login=login,
            encrypted_token=encrypt_github_token(token, settings),
        )
    )
    session.commit()
    return GitHubConnectionOut(connected=True, login=login, available=True)


@router.delete("/connection", status_code=status.HTTP_204_NO_CONTENT)
def disconnect(user: UserDep, session: SessionDep) -> Response:
    session.execute(delete(GitHubIntegration).where(GitHubIntegration.owner_id == user.id))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
