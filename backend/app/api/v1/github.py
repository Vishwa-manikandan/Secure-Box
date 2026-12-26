from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.integrations.github.client import GitHubClient, GitHubError

router = APIRouter(prefix="/github", tags=["github"])


@router.get("/repos", response_model=list[str])
async def list_repos():
    """Repositories the configured token can read, as suggestions. Empty without a token."""
    if not settings.GITHUB_TOKEN:
        return []
    try:
        async with GitHubClient(settings.GITHUB_TOKEN) as github:
            return await github.list_repositories()
    except GitHubError as e:
        raise HTTPException(502, str(e))
