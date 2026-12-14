"""GitHub repository import and synchronization.

Repositories are downloaded as tarballs from the GitHub API and extracted into
a managed directory. Extraction never follows links and never writes outside
the target directory. The stored project always points at the managed copy, so
a scan never depends on a developer machine.
"""

from __future__ import annotations

import re
import shutil
import tarfile
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import (
    GitHubDisabledError,
    GitHubImportError,
    GitHubRepositoryNotFoundError,
    ProjectNotFoundError,
    ProjectScanActiveError,
)
from app.core.paths import scan_target_key
from app.db.models import ActiveScan, Project, Scan, User, utcnow
from app.services.scans import TERMINAL_STATUSES, ScanService

_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
_TOP_LEVEL_STRIP = 1


@dataclass(slots=True)
class RepositorySnapshot:
    owner: str
    name: str
    full_name: str
    ref: str
    commit_sha: str
    files: int
    bytes: int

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
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Securebox",
        }
        if settings.github_token is not None:
            headers["Authorization"] = f"Bearer {settings.github_token.get_secret_value()}"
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
            if status in {401, 403}:
                raise GitHubImportError(
                    "GitHub denied access. Check the configured token and its permissions."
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

    def repository(self, owner: str, repo: str) -> dict[str, Any]:
        return self._get_json(f"/repos/{owner}/{repo}")

    def resolve_commit(self, owner: str, repo: str, ref: str) -> str:
        body = self._get_json(f"/repos/{owner}/{repo}/commits/{ref}")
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
            with self._client.stream("GET", f"/repos/{owner}/{repo}/tarball/{ref}") as response:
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
            files=files,
            bytes=extracted_bytes,
        )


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
        client: GitHubClient | None = None,
        scan_service: ScanService | None = None,
    ) -> None:
        self.session = session
        self.settings = settings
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
        branch = (ref or default_branch).strip()
        if not branch or len(branch) > 255 or any(ch in branch for ch in "\r\n"):
            raise GitHubImportError("The branch name is invalid.")
        destination = self._repository_path(owner, repo)
        self._ensure_target_idle(destination)
        commit_sha = client.resolve_commit(owner, repo, branch)

        self._ensure_target_idle(destination)
        prepared, extracted_files, extracted_bytes = self._prepare_workspace(
            client, owner, repo, branch, commit_sha
        )
        self._replace_directory(prepared, destination)

        now = utcnow()
        project = self._find_project(f"{owner}/{repo}")
        if project is None:
            project = Project(
                owner=self._ensure_owner(),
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
        if project is None:
            raise ProjectNotFoundError(f"Project {project_id} was not found.")
        if project.source_type != "github" or not project.external_id:
            raise GitHubImportError("Only imported GitHub projects can be synchronized.")
        self._ensure_target_idle(self._repository_path_for(project), project_id=project.id)
        client = self._require_client()
        owner, repo = parse_repository(project.external_id)
        branch = (ref or project.default_branch or "main").strip()
        if not branch or len(branch) > 255 or any(ch in branch for ch in "\r\n"):
            raise GitHubImportError("The branch name is invalid.")

        try:
            metadata = client.repository(owner, repo)
            default_branch = _optional_str(metadata.get("default_branch")) or project.default_branch
            commit_sha = client.resolve_commit(owner, repo, branch)
            destination = self._repository_path(owner, repo)
            self._ensure_target_idle(destination, project_id=project.id)
            prepared, extracted_files, extracted_bytes = self._prepare_workspace(
                client, owner, repo, branch, commit_sha
            )
            self._replace_directory(prepared, destination)
        except Exception as exc:
            project.last_sync_error = _error_text(exc)
            self.session.commit()
            raise

        project.default_branch = default_branch
        project.repository_path = destination.as_posix()
        project.last_commit_sha = commit_sha
        project.last_synced_at = utcnow()
        project.last_sync_error = None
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
    ) -> tuple[Path, int, int]:
        root = self.settings.resolved_projects_root
        root.mkdir(parents=True, exist_ok=True)
        prepared = Path(tempfile.mkdtemp(prefix="securebox-import-", dir=root))
        target = prepared / "repo"
        try:
            snapshot = client.download(owner, repo, branch, commit_sha, target)
        except BaseException:
            shutil.rmtree(prepared, ignore_errors=True)
            raise
        return prepared, snapshot.files, snapshot.bytes

    def _repository_path(self, owner: str, repo: str) -> Path:
        root = self.settings.resolved_projects_root
        destination = (root / owner.lower() / repo.lower()).resolve()
        if not destination.is_relative_to(root):
            raise GitHubImportError("The repository path is outside the projects directory.")
        return destination

    def _repository_path_for(self, project: Project) -> Path:
        """Managed directory this project uses, even before the first download."""
        owner, repo = parse_repository(project.external_id or "")
        return self._repository_path(owner, repo)

    def _ensure_target_idle(self, destination: Path, *, project_id: int | None = None) -> None:
        """Refuse to move files while a scan of this target is queued or running."""
        self.session.expire_all()
        scan_id = self._active_scan_id(destination, project_id)
        if scan_id is None:
            return
        raise ProjectScanActiveError(
            "A scan of this project is queued or running. Wait for it to finish "
            "or cancel it before importing or synchronizing.",
            details={"scanId": scan_id},
        )

    def _active_scan_id(self, destination: Path, project_id: int | None) -> str | None:
        lock = self.session.scalar(
            select(ActiveScan).where(ActiveScan.target_key == scan_target_key(destination))
        )
        if lock is not None:
            locked = self.session.get(Scan, lock.scan_id)
            if locked is not None and locked.status not in TERMINAL_STATUSES:
                return locked.id
        if project_id is None:
            return None
        active = self.session.scalar(
            select(Scan)
            .where(Scan.project_id == project_id, Scan.status.not_in(TERMINAL_STATUSES))
            .order_by(Scan.created_at.desc())
        )
        return active.id if active is not None else None

    def _replace_directory(self, prepared: Path, destination: Path) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        backup: Path | None = None
        if destination.exists():
            backup = destination.with_name(f"{destination.name}.old-{uuid4().hex}")
            destination.rename(backup)
        try:
            (prepared / "repo").rename(destination)
        except OSError:
            if backup is not None and not destination.exists():
                backup.rename(destination)
            raise
        finally:
            shutil.rmtree(prepared, ignore_errors=True)
        if backup is not None:
            shutil.rmtree(backup, ignore_errors=True)

    def _find_project(self, full_name: str) -> Project | None:
        return self.session.scalar(select(Project).where(Project.external_id == full_name))

    def _ensure_owner(self) -> User:
        owner = self.session.scalar(select(User).where(User.username == "local-owner"))
        if owner is not None:
            return owner
        owner = User(username="local-owner", password_hash="!", is_active=False)
        self.session.add(owner)
        self.session.flush()
        return owner

    def _start_scan(
        self, project: Project, snapshot: RepositorySnapshot, *, name: str | None = None
    ) -> Scan | None:
        service = self._scan_service
        if service is None:
            return None
        label = name.strip() if name and name.strip() else f"{snapshot.full_name} @ {snapshot.ref}"
        scan = service.create(
            project.repository_path,
            label[:120],
            commit_sha=snapshot.commit_sha,
            branch=snapshot.ref,
        )
        scan.project_id = project.id
        self.session.commit()
        return scan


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
]
