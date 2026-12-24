import httpx


class GitHubError(Exception):
    def __init__(self, status_code: int):
        self.status_code = status_code


class GitHubClient:
    BASE_URL = "https://api.github.com"

    def __init__(self, token: str, transport: httpx.AsyncBaseTransport | None = None):
        self.token = token
        self.transport = transport

    async def list_repositories(self) -> list[dict]:
        """The token's most recently pushed repositories, up to 100."""
        async with httpx.AsyncClient(
            base_url=self.BASE_URL,
            transport=self.transport,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "Securebox",
            },
        ) as client:
            try:
                response = await client.get("/user/repos", params={"per_page": 100, "sort": "pushed"})
            except httpx.HTTPError as e:
                raise GitHubError(502) from e
        if response.status_code != 200:
            raise GitHubError(response.status_code)
        return [
            {"full_name": r["full_name"], "private": r["private"], "default_branch": r["default_branch"]}
            for r in response.json()
        ]
