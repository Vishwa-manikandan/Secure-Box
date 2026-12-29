"""GitHub repository import and synchronization.

Repositories are downloaded as tarballs from the GitHub API and extracted into
a managed directory. Extraction never follows links and never writes outside
the target directory. The stored project always points at the managed copy, so
a scan never depends on a developer machine.
"""

from __future__ import annotations

import base64
import re
import shutil
import tarfile
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import (
    GitHubDisabledError,
    GitHubImportError,
    GitHubRepositoryNotFoundError,
    InvalidTokenError,
    ProjectNotFoundError,
)
from app.core.security import decrypt_github_token
from app.db.models import GitHubIntegration, Project, Scan, User, utcnow
from app.services.project_storage import ensure_target_idle, replace_directory, user_root
from app.services.scans import ScanService

_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
_TOP_LEVEL_STRIP = 1
# Each costs one request, and people without a token get 60 an hour.
MAX_EXTRA_FILES = 30


@dataclass(slots=True)
class RepositorySnapshot:
    owner: str
    name: str
    full_name: str
    ref: str
    commit_sha: str
    files: int
    bytes: int
    note: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "owner": self.owner,
            "name": self.name,
            "full_name": self.full_name,
            "ref": self.ref,
            "commit_sha": self.commit_sha,
            "files": self.files,
            "bytes": self.bytes,
        }


def parse_repository(value: str) -> tuple[str, str]:
    """Accept ``owner/repo`` or a GitHub URL and return ``(owner, repo)``."""
    raw = (value or "").strip().rstrip("/")
    if not raw:
        raise GitHubImportError("A repository is required.")
    if raw.startswith("git@"):
        host, _, path = raw.partition(":")
        if host.removeprefix("git@") != "github.com":
            raise GitHubImportError("Only GitHub repositories are supported.")
        raw = path
    elif "://" in raw:
        without_scheme = raw.split("://", 1)[1]
        host, _, path = without_scheme.partition("/")
        if host not in {"github.com", "www.github.com"}:
            raise GitHubImportError("Only GitHub repositories are supported.")
        raw = path
    if raw.endswith(".git"):
        raw = raw[: -len(".git")]
    parts = [part for part in raw.split("/") if part]
    if len(parts) != 2:
        raise GitHubImportError(
            "Use the form owner/repository or https://github.com/owner/repository."
        )
    owner, repo = parts
    if not _NAME.match(owner) or not _NAME.match(repo):
        raise GitHubImportError("The repository owner or name contains invalid characters.")
    if owner in {".", ".."} or repo in {".", ".."}:
        raise GitHubImportError("Invalid repository name.")
    return owner, repo


class GitHubClient:
    """Small GitHub API client. Tests inject an ``httpx`` transport."""

    def __init__(
        self,
        settings: Settings,
        *,
        user_token: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.has_user_token = user_token is not None
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Securebox",
        }
        token = user_token
        if token is None and settings.github_token is not None:
            token = settings.github_token.get_secret_value()
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        self._client = httpx.Client(
            base_url=settings.github_api_base.rstrip("/"),
            headers=headers,
            timeout=settings.github_timeout_seconds,
            follow_redirects=True,
            transport=transport,
        )
        self.settings = settings

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> GitHubClient:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _get_json(self, path: str) -> dict[str, Any]:
        try:
            response = self._client.get(path)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status == 404:
                raise GitHubRepositoryNotFoundError(
                    "The GitHub repository or branch was not found."
                ) from exc
            if status == 429 or exc.response.headers.get("x-ratelimit-remaining") == "0":
                raise GitHubImportError(
                    "GitHub's hourly request limit is used up. Try again later, or connect "
                    "a GitHub token in Settings to get a higher limit."
                ) from exc
            if status in {401, 403}:
                raise GitHubImportError(
                    "GitHub denied access. Check the GitHub token in Settings and its permissions."
                ) from exc
            raise GitHubImportError(f"GitHub returned HTTP {status}.") from exc
        except httpx.HTTPError as exc:
            raise GitHubImportError("The GitHub API could not be reached.") from exc
        try:
            body = response.json()
        except ValueError as exc:
            raise GitHubImportError("GitHub returned an invalid response.") from exc
        if not isinstance(body, dict):
            raise GitHubImportError("GitHub returned an invalid response.")
        return body

    def viewer_login(self) -> str:
        login = self._get_json("/user").get("login")
        if not isinstance(login, str) or not login:
            raise GitHubImportError("GitHub did not recognize this token.")
        return login

    def repository(self, owner: str, repo: str) -> dict[str, Any]:
        body = self._get_json(f"/repos/{owner}/{repo}")
        if body.get("private") and not self.has_user_token:
            # Reachable only through the operator's token. Do not reveal it.
            raise GitHubRepositoryNotFoundError("The GitHub repository or branch was not found.")
        return body

    def resolve_commit(self, owner: str, repo: str, ref: str) -> str:
        body = self._get_json(f"/repos/{owner}/{repo}/commits/{quote(ref, safe='/')}")
        sha = body.get("sha")
        if not isinstance(sha, str) or not sha:
            raise GitHubImportError("GitHub did not return a commit for this branch.")
        return sha

    def download(
        self, owner: str, repo: str, ref: str, commit_sha: str, destination: Path
    ) -> RepositorySnapshot:
        destination.mkdir(parents=True, exist_ok=False)
        archive_path = destination.parent / f"{destination.name}.tar.gz"
        max_bytes = self.settings.max_repository_bytes
        max_files = self.settings.max_repository_files
        try:
            with self._client.stream(
                "GET", f"/repos/{owner}/{repo}/tarball/{commit_sha}"
            ) as response:
                try:
                    response.raise_for_status()
                except httpx.HTTPStatusError as exc:
                    status = exc.response.status_code
                    if status == 404:
                        raise GitHubRepositoryNotFoundError(
                            "The GitHub repository or branch was not found."
                        ) from exc
                    raise GitHubImportError(f"GitHub returned HTTP {status}.") from exc
                total = 0
                with archive_path.open("wb") as handle:
                    for chunk in response.iter_bytes(65536):
                        total += len(chunk)
                        if total > max_bytes:
                            raise GitHubImportError(
                                "The repository archive exceeds the maximum size."
                            )
                        handle.write(chunk)
            files, extracted_bytes = _extract_archive(
                archive_path,
                destination,
                max_bytes=max_bytes,
                max_files=max_files,
            )
            added, added_bytes, note = self._add_left_out(
                owner,
                repo,
                commit_sha,
                destination,
                room_files=max_files - files,
                room_bytes=max_bytes - extracted_bytes,
            )
        except BaseException:
            shutil.rmtree(destination, ignore_errors=True)
            archive_path.unlink(missing_ok=True)
            raise
        finally:
            archive_path.unlink(missing_ok=True)

        return RepositorySnapshot(
            owner=owner,
            name=repo,
            full_name=f"{owner}/{repo}",
            ref=ref,
            commit_sha=commit_sha,
            files=files + added,
            bytes=extracted_bytes + added_bytes,
            note=note,
        )

    def _add_left_out(
        self,
        owner: str,
        repo: str,
        commit_sha: str,
        destination: Path,
        *,
        room_files: int,
        room_bytes: int,
    ) -> tuple[int, int, str | None]:
        """Fetch files that ``export-ignore`` keeps out of GitHub's archives.

        A secret in such a file is just as public, so the scan must read it.
        """
        try:
            tree = self._get_json(f"/repos/{owner}/{repo}/git/trees/{commit_sha}?recursive=1")
        except (GitHubImportError, GitHubRepositoryNotFoundError):
            return 0, 0, "Could not confirm that GitHub's download holds every file."
        root = destination.resolve()
        entries = [item for item in tree.get("tree") or [] if isinstance(item, dict)]
        submodules = sum(item.get("type") == "commit" for item in entries)
        missing = []
        for item in entries:
            # Mode 120000 is a link. Links are never extracted.
            if item.get("type") != "blob" or item.get("mode") == "120000":
                continue
            parts = str(item.get("path") or "").split("/")
            target = destination.joinpath(*parts)
            if any(part in {"", ".", ".."} for part in parts) or "\\" in str(item["path"]):
                continue
            if not target.resolve().is_relative_to(root) or target.exists():
                continue
            missing.append((target, str(item.get("sha")), int(item.get("size") or 0)))
        added = added_bytes = 0
        for target, sha, size in missing[:MAX_EXTRA_FILES]:
            if added >= room_files or added_bytes + size > room_bytes:
                break
            if not re.fullmatch(r"[0-9a-f]{40,64}", sha):
                continue
            try:
                blob = self._get_json(f"/repos/{owner}/{repo}/git/blobs/{sha}")
                data = base64.b64decode(str(blob.get("content") or ""))
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            except (GitHubImportError, GitHubRepositoryNotFoundError, ValueError, OSError):
                break
            added += 1
            added_bytes += len(data)
        notes = []
        if tree.get("truncated"):
            notes.append("The repository is too large to confirm that every file was downloaded.")
        if len(missing) > added:
            notes.append(
                f"GitHub left {len(missing) - added} files out of the download, so they were "
                "not checked."
            )
        if submodules:
            notes.append(
                f"{submodules} linked repositories (submodules) are not part of this scan. "
                "Add them as projects of their own."
            )
        return added, added_bytes, " ".join(notes) or None


def _extract_archive(
    archive_path: Path, destination: Path, *, max_bytes: int, max_files: int
) -> tuple[int, int]:
    """Extract a tar archive with strict path, size and file-count limits."""
    root = destination.resolve()
    total_bytes = 0
    total_files = 0
    try:
        with tarfile.open(archive_path, "r:gz") as archive:
            for member in archive:
                parts = [part for part in member.name.replace("\\", "/").split("/") if part]
                if len(parts) <= _TOP_LEVEL_STRIP:
                    if member.isdir():
                        continue
                    raise GitHubImportError("The repository archive has an invalid layout.")
                if member.isdir():
                    safe = destination.joinpath(*parts[_TOP_LEVEL_STRIP:])
                    _ensure_inside(safe, root)
                    safe.mkdir(parents=True, exist_ok=True)
                    continue
                if not member.isfile():
                    # Symbols links, devices and pipes are never extracted.
                    continue
                parts = parts[_TOP_LEVEL_STRIP:]
                if any(part in {".", ".."} for part in parts) or ":" in parts[0]:
                    raise GitHubImportError("The repository archive contains an unsafe path.")
                target = destination.joinpath(*parts)
                _ensure_inside(target, root)
                total_files += 1
                total_bytes += member.size
                if total_files > max_files:
                    raise GitHubImportError("The repository contains too many files.")
                if total_bytes > max_bytes:
                    raise GitHubImportError("The repository exceeds the maximum extracted size.")
                target.parent.mkdir(parents=True, exist_ok=True)
                source = archive.extractfile(member)
                if source is None:
                    continue
                with source, target.open("wb") as handle:
                    shutil.copyfileobj(source, handle, 65536)
    except tarfile.TarError as exc:
        raise GitHubImportError("The repository archive could not be read.") from exc
    return total_files, total_bytes


def _ensure_inside(target: Path, root: Path) -> None:
    resolved = target.resolve()
    if not resolved.is_relative_to(root):
        raise GitHubImportError("The repository archive contains an unsafe path.")


class GitHubImportService:
    def __init__(
        self,
        session: Session,
        settings: Settings,
        *,
        owner_id: int,
        client: GitHubClient | None = None,
        scan_service: ScanService | None = None,
    ) -> None:
        self.session = session
        self.settings = settings
        self.owner_id = owner_id
        self._client = client
        self._scan_service = scan_service

    def _require_client(self) -> GitHubClient:
        if not self.settings.github_enabled:
            raise GitHubDisabledError(
                "GitHub import is disabled. Set SECUREBOX_GITHUB_ENABLED=true."
            )
        if self._client is None:
            self._client = GitHubClient(self.settings)
        return self._client

    def import_repository(
        self,
        repository: str,
        *,
        ref: str | None = None,
        name: str | None = None,
        scan: bool = True,
    ) -> tuple[Project, RepositorySnapshot, Scan | None]:
        client = self._require_client()
        owner, repo = parse_repository(repository)
        metadata = client.repository(owner, repo)
        default_branch = _optional_str(metadata.get("default_branch")) or "main"
        branch = _valid_ref(ref or default_branch)
        destination = self._repository_path(owner, repo)
        ensure_target_idle(self.session, destination)
        commit_sha = client.resolve_commit(owner, repo, branch)

        ensure_target_idle(self.session, destination)
        prepared, extracted_files, extracted_bytes, note = self._prepare_workspace(
            client, owner, repo, branch, commit_sha
        )
        replace_directory(prepared, destination)

        now = utcnow()
        project = self._find_project(f"{owner}/{repo}")
        if project is None:
            project = Project(
                owner_id=self.owner_id,
                name=(name or repo).strip()[:255],
                source_type="github",
                repository_path=destination.as_posix(),
                repository_name=f"{owner}/{repo}",
                default_branch=default_branch,
                external_id=f"{owner}/{repo}",
            )
            self.session.add(project)
        else:
            if name and name.strip():
                project.name = name.strip()[:255]
            project.repository_path = destination.as_posix()
            project.repository_name = f"{owner}/{repo}"
            project.default_branch = default_branch
            project.source_type = "github"
        project.last_commit_sha = commit_sha
        project.last_synced_at = now
        project.last_sync_error = None
        project.import_note = note
        self.session.commit()
        self.session.refresh(project)

        snapshot = RepositorySnapshot(
            owner=owner,
            name=repo,
            full_name=f"{owner}/{repo}",
            ref=branch,
            commit_sha=commit_sha,
            files=extracted_files,
            bytes=extracted_bytes,
        )
        created_scan = self._start_scan(project, snapshot, name=name) if scan else None
        return project, snapshot, created_scan

    def sync(
        self,
        project_id: int,
        *,
        ref: str | None = None,
        scan: bool = True,
    ) -> tuple[Project, RepositorySnapshot, Scan | None]:
        project = self.session.get(Project, project_id)
        if project is None or project.owner_id != self.owner_id:
            raise ProjectNotFoundError(f"Project {project_id} was not found.")
        if project.source_type != "github" or not project.external_id:
            raise GitHubImportError("Only imported GitHub projects can be synchronized.")
        ensure_target_idle(self.session, self._repository_path_for(project), project_id=project.id)
        client = self._require_client()
        owner, repo = parse_repository(project.external_id)
        branch = _valid_ref(ref or project.default_branch or "main")

        try:
            metadata = client.repository(owner, repo)
            default_branch = _optional_str(metadata.get("default_branch")) or project.default_branch
            commit_sha = client.resolve_commit(owner, repo, branch)
            destination = self._repository_path(owner, repo)
            ensure_target_idle(self.session, destination, project_id=project.id)
            prepared, extracted_files, extracted_bytes, note = self._prepare_workspace(
                client, owner, repo, branch, commit_sha
            )
            replace_directory(prepared, destination)
        except Exception as exc:
            project.last_sync_error = _error_text(exc)
            self.session.commit()
            raise

        project.default_branch = default_branch
        project.repository_path = destination.as_posix()
        project.last_commit_sha = commit_sha
        project.last_synced_at = utcnow()
        project.last_sync_error = None
        project.import_note = note
        self.session.commit()
        self.session.refresh(project)

        snapshot = RepositorySnapshot(
            owner=owner,
            name=repo,
            full_name=f"{owner}/{repo}",
            ref=branch,
            commit_sha=commit_sha,
            files=extracted_files,
            bytes=extracted_bytes,
        )
        created_scan = self._start_scan(project, snapshot) if scan else None
        return project, snapshot, created_scan

    # -- helpers --------------------------------------------------------

    def _prepare_workspace(
        self, client: GitHubClient, owner: str, repo: str, branch: str, commit_sha: str
    ) -> tuple[Path, int, int, str | None]:
        root = self.settings.resolved_projects_root
        root.mkdir(parents=True, exist_ok=True)
        prepared = Path(tempfile.mkdtemp(prefix="securebox-import-", dir=root))
        target = prepared / "repo"
        try:
            snapshot = client.download(owner, repo, branch, commit_sha, target)
        except BaseException:
            shutil.rmtree(prepared, ignore_errors=True)
            raise
        return prepared, snapshot.files, snapshot.bytes, snapshot.note

    def _repository_path(self, owner: str, repo: str) -> Path:
        root = user_root(self.settings, self.owner_id)
        destination = (root / "github" / owner.lower() / repo.lower()).resolve()
        if not destination.is_relative_to(root):
            raise GitHubImportError("The repository path is outside the projects directory.")
        return destination

    def _repository_path_for(self, project: Project) -> Path:
        """Managed directory this project uses, even before the first download."""
        owner, repo = parse_repository(project.external_id or "")
        return self._repository_path(owner, repo)

    def _find_project(self, full_name: str) -> Project | None:
        return self.session.scalar(
            select(Project).where(
                Project.owner_id == self.owner_id,
                func.lower(Project.external_id) == full_name.lower(),
            )
        )

    def _start_scan(
        self, project: Project, snapshot: RepositorySnapshot, *, name: str | None = None
    ) -> Scan | None:
        service = self._scan_service
        if service is None:
            return None
        label = name.strip() if name and name.strip() else f"{snapshot.full_name} @ {snapshot.ref}"
        return service.create_for_project(project, label[:120], branch=snapshot.ref)


def _valid_ref(value: str) -> str:
    ref = value.strip()
    if (
        not ref
        or len(ref) > 255
        or ".." in ref
        or ref.startswith(("/", "-"))
        or any(ch.isspace() or ord(ch) < 32 or ch in "~^:?*[\\" for ch in ref)
    ):
        raise GitHubImportError("The branch name is invalid.")
    return ref


def stored_github_token(session: Session, user: User, settings: Settings) -> str | None:
    """Decrypt the user's own GitHub token, if one is connected and readable."""
    if settings.github_credentials_key is None:
        return None
    row = session.scalar(
        select(GitHubIntegration).where(
            GitHubIntegration.owner_id == user.id, GitHubIntegration.status == "active"
        )
    )
    if row is None:
        return None
    try:
        return decrypt_github_token(row.encrypted_token, settings)
    except InvalidTokenError:
        return None


def _optional_str(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _error_text(exc: BaseException) -> str:
    from app.core.logging import redact_text

    return redact_text(str(exc))[:240]


__all__ = [
    "GitHubClient",
    "GitHubImportService",
    "RepositorySnapshot",
    "parse_repository",
    "stored_github_token",
]
