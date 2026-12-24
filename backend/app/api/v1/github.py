from typing import Annotated

from fastapi import APIRouter, Header, HTTPException

from app.integrations.github.client import GitHubClient, GitHubError

router = APIRouter(prefix="/github", tags=["github"])


# The token travels in a header because URLs end up in access logs.
@router.get("/repos")
async def list_repos(x_github_token: Annotated[str, Header()]):
    try:
        return await GitHubClient(x_github_token).list_repositories()
    except GitHubError as e:
        if e.status_code == 401:
            raise HTTPException(401, "GitHub did not accept this token")
        raise HTTPException(502, "GitHub could not be reached or refused the request")
