import re
from pathlib import Path

import httpx

_REPOSITORY = re.compile(
    r"(?:(?:https?://)?(?:www\.)?github\.com/|git@github\.com:)?"
    r"(?P<owner>[A-Za-z0-9][A-Za-z0-9-]{0,38})/(?P<name>[\w.-]{1,100}?)(?:\.git)?/?",
    re.ASCII,
)


class GitHubError(Exception):
    """The message is written for the person using Securebox."""


def parse_repository(value: str) -> str:
    """Turn a GitHub address, or owner/name, into owner/name."""
    match = _REPOSITORY.fullmatch(value.strip())
    if not match or match["name"] in (".", ".."):
        raise ValueError("Enter a GitHub repository as owner/name or its github.com address")
    return f"{match['owner']}/{match['name']}"


class GitHubClient:
    BASE_URL = "https://api.github.com"
    MAX_DOWNLOAD_BYTES = 300 * 1024 * 1024
    # Tests replace this to answer without a network.
    transport: httpx.AsyncBaseTransport | None = None

    def __init__(self, token: str | None = None):
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "Securebox"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self.has_token = bool(token)
        # Downloads redirect to another host; httpx drops the Authorization header on the way.
        self._http = httpx.AsyncClient(
            base_url=self.BASE_URL, headers=headers, transport=self.transport, follow_redirects=True, timeout=30
        )

    async def __aenter__(self) -> "GitHubClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        await self._http.aclose()

    def _check(self, response: httpx.Response, repository: str = "") -> None:
        status = response.status_code
        if status == 200:
            return
        if status == 401:
            raise GitHubError("GitHub did not accept the GITHUB_TOKEN in .env. It may have expired.")
        if status == 429 or (status == 403 and response.headers.get("x-ratelimit-remaining") == "0"):
            hint = "" if self.has_token else " Setting GITHUB_TOKEN in .env raises the limit."
            raise GitHubError(f"GitHub's hourly request limit is used up. Try again later.{hint}")
        if status == 409:
            raise GitHubError(f"{repository} has no commits yet")
        if status in (403, 404):
            hint = (
                "Check the name, and that your GITHUB_TOKEN can read it."
                if self.has_token
                else "Check the name. A private repository needs a GITHUB_TOKEN in .env."
            )
            raise GitHubError(f"GitHub can't find or open {repository or 'this'}. {hint}")
        raise GitHubError(f"GitHub answered with an error ({status}). Try again later.")

    async def _get(self, url: str, repository: str = "", **kwargs) -> httpx.Response:
        try:
            response = await self._http.get(url, **kwargs)
        except httpx.HTTPError as e:
            raise GitHubError("Could not reach GitHub. Check the internet connection.") from e
        self._check(response, repository)
        return response

    async def list_repositories(self) -> list[str]:
        """The token's most recently pushed repositories, up to 100."""
        response = await self._get("/user/repos", params={"per_page": 100, "sort": "pushed"})
        return [r["full_name"] for r in response.json()]

    async def canonical_name(self, repository: str) -> str:
        """Confirms the repository can be read, and returns its name as GitHub spells it."""
        return (await self._get(f"/repos/{repository}", repository)).json()["full_name"]

    async def latest_commit(self, repository: str) -> str:
        response = await self._get(
            f"/repos/{repository}/commits/HEAD", repository, headers={"Accept": "application/vnd.github.sha"}
        )
        return response.text.strip()

    async def list_tree(self, repository: str, commit: str) -> tuple[dict[str, str], bool]:
        """Every path in the commit with its git type, and whether the list is complete."""
        response = await self._get(f"/repos/{repository}/git/trees/{commit}", repository, params={"recursive": 1})
        body = response.json()
        return {e["path"]: e["type"] for e in body["tree"] if e["type"] != "tree"}, not body["truncated"]

    async def download(self, repository: str, commit: str, destination: Path) -> None:
        """Save the commit as a .tar.gz file."""
        size = 0
        try:
            async with self._http.stream("GET", f"/repos/{repository}/tarball/{commit}") as response:
                self._check(response, repository)
                with open(destination, "wb") as f:
                    async for chunk in response.aiter_raw():
                        size += len(chunk)
                        if size > self.MAX_DOWNLOAD_BYTES:
                            raise GitHubError("This repository is too large to scan (over 300 MB compressed)")
                        f.write(chunk)
        except httpx.HTTPError as e:
            raise GitHubError("The download from GitHub was interrupted. Try again.") from e
