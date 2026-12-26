"""Projects owned by one user: ZIP uploads, rescans and deletion."""

from __future__ import annotations

import hashlib
import shutil
import tempfile
import zipfile
import zlib
from pathlib import Path, PurePosixPath
from uuid import uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ProjectNotFoundError, UploadError
from app.db.models import Project, Remediation, Scan, utcnow
from app.services.project_storage import (
    ensure_target_idle,
    project_source,
    replace_directory,
    user_root,
)
from app.services.scans import ScanService

_CHUNK = 65_536
_SYMLINK_MODE = 0o120000


def extract_zip(archive_path: Path, destination: Path, *, max_bytes: int, max_files: int) -> int:
    """Extract a ZIP with path, size and count limits. Links are never created."""
    destination.mkdir(parents=True)
    root = destination.resolve()
    total = 0
    files = 0
    try:
        with zipfile.ZipFile(archive_path) as archive:
            for info in archive.infolist():
                name = info.filename.replace("\\", "/")
                parts = PurePosixPath(name).parts
                if (
                    name.startswith("/")
                    or "\x00" in name
                    or any(part == ".." or ":" in part for part in parts)
                ):
                    raise UploadError("The archive contains an unsafe path.")
                if not parts or parts[0] == "__MACOSX":
                    continue
                if (info.external_attr >> 16) & 0o170000 == _SYMLINK_MODE:
                    continue
                target = destination.joinpath(*parts)
                if not target.resolve().is_relative_to(root):
                    raise UploadError("The archive contains an unsafe path.")
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                files += 1
                if files > max_files:
                    raise UploadError(f"The archive has more than {max_files} files.")
                target.parent.mkdir(parents=True, exist_ok=True)
                # Count real bytes: sizes declared in a ZIP header can lie.
                with archive.open(info) as source, target.open("wb") as handle:
                    while chunk := source.read(_CHUNK):
                        total += len(chunk)
                        if total > max_bytes:
                            raise UploadError("The archive is too large once extracted.")
                        handle.write(chunk)
    except (
        zipfile.BadZipFile,
        zlib.error,
        EOFError,
        NotImplementedError,
        RuntimeError,  # encrypted members
        OSError,
    ) as exc:
        raise UploadError("The file is not a readable ZIP archive.") from exc
    if files == 0:
        raise UploadError("The archive contains no files.")
    return files


def _file_digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def list_projects(
    session: Session, owner_id: int, *, limit: int, offset: int, query: str = ""
) -> tuple[list[Project], int]:
    """One page of a person's projects, the ones changed last first."""
    filters = [Project.owner_id == owner_id]
    for word in query.split()[:10]:
        filters.append(
            or_(
                Project.name.icontains(word, autoescape=True),
                Project.repository_name.icontains(word, autoescape=True),
            )
        )
    total = session.scalar(select(func.count()).select_from(Project).where(*filters))
    rows = session.scalars(
        select(Project)
        .where(*filters)
        .order_by(Project.updated_at.desc(), Project.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [*rows], int(total or 0)


class ProjectService:
    def __init__(
        self,
        session: Session,
        settings: Settings,
        *,
        owner_id: int,
        scan_service: ScanService | None = None,
    ) -> None:
        self.session = session
        self.settings = settings
        self.owner_id = owner_id
        self._scan_service = scan_service

    def get(self, project_id: int) -> Project:
        project = self.session.get(Project, project_id)
        if project is None or project.owner_id != self.owner_id:
            raise ProjectNotFoundError(f"Project {project_id} was not found.")
        return project

    def list(self, *, limit: int, offset: int, query: str = "") -> tuple[list[Project], int]:
        return list_projects(self.session, self.owner_id, limit=limit, offset=offset, query=query)

    def upload(self, archive: Path, name: str, *, project_id: int | None = None) -> Project:
        """Store an uploaded ZIP as a new project, or as a new version of one."""
        label = " ".join(name.split())[:255]
        if project_id is not None:
            project = self.get(project_id)
            if project.source_type != "upload":
                raise UploadError("Only uploaded projects accept a new ZIP. Use sync instead.")
            destination = Path(project.repository_path)
            ensure_target_idle(self.session, destination, project_id=project.id)
        else:
            if not label:
                raise UploadError("Give the project a name.")
            destination = user_root(self.settings, self.owner_id) / "uploads" / uuid4().hex
            project = Project(
                owner_id=self.owner_id,
                name=label,
                source_type="upload",
                repository_path=destination.as_posix(),
            )

        root = self.settings.resolved_projects_root
        root.mkdir(parents=True, exist_ok=True)
        prepared = Path(tempfile.mkdtemp(prefix="securebox-upload-", dir=root))
        try:
            extract_zip(
                archive,
                prepared / "repo",
                max_bytes=self.settings.max_repository_bytes,
                max_files=self.settings.max_repository_files,
            )
            digest = _file_digest(archive)
            replace_directory(prepared, destination)
        finally:
            shutil.rmtree(prepared, ignore_errors=True)

        project.last_commit_sha = digest
        project.last_synced_at = utcnow()
        self.session.add(project)
        self.session.commit()
        self.session.refresh(project)
        return project

    def scan(self, project: Project) -> Scan:
        if self._scan_service is None:
            raise RuntimeError("A scan service is required to scan a project.")
        project_source(project, self.settings)
        return self._scan_service.create_for_project(project)

    def delete(self, project_id: int) -> None:
        project = self.get(project_id)
        ensure_target_idle(self.session, Path(project.repository_path), project_id=project.id)
        path = Path(project.repository_path).resolve(strict=False)
        managed = user_root(self.settings, self.owner_id)
        workspaces = self.session.scalars(
            select(Remediation.id)
            .join(Scan, Scan.id == Remediation.scan_id)
            .where(Scan.project_id == project.id)
        ).all()
        self.session.delete(project)
        self.session.commit()
        if path != managed and path.is_relative_to(managed):
            shutil.rmtree(path, ignore_errors=True)
        for remediation_id in workspaces:
            shutil.rmtree(
                self.settings.resolved_workspace_root / remediation_id, ignore_errors=True
            )

    def delete_all(self) -> None:
        ids = self.session.scalars(
            select(Project.id).where(Project.owner_id == self.owner_id)
        ).all()
        for project_id in ids:
            self.delete(project_id)
        shutil.rmtree(user_root(self.settings, self.owner_id), ignore_errors=True)
