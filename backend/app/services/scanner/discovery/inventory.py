import os
import stat
from dataclasses import dataclass, field
from pathlib import Path


class MissingFolderError(Exception):
    pass


@dataclass
class RepoInventory:
    """What a scan will read, and everything it will not."""

    files: list[str] = field(default_factory=list)
    # Relative path -> reason.
    skipped_files: dict[str, str] = field(default_factory=dict)
    excluded_folders: list[str] = field(default_factory=list)


class DiscoveryService:
    EXCLUSIONS = {
        ".git", ".svn", ".hg", "node_modules", "venv", ".venv", "__pycache__",
        "dist", "build", ".next", ".idea", ".vscode", "target",
    }
    MAX_FILE_BYTES = 5 * 1024 * 1024

    def __init__(self, root_path: str):
        self.root_path = Path(root_path)

    def _skip_reason(self, path: Path) -> str | None:
        try:
            info = path.lstat()
            # A link in a scanned repository could point at any file on this machine.
            if stat.S_ISLNK(info.st_mode):
                return "link"
            if not stat.S_ISREG(info.st_mode):
                return "special file"
            if info.st_size > self.MAX_FILE_BYTES:
                return "over 5 MB"
            with open(path, "rb") as f:
                return "binary" if b"\x00" in f.read(1024) else None
        except OSError:
            return "unreadable"

    def scan(self) -> RepoInventory:
        if not self.root_path.is_dir():
            raise MissingFolderError("The repository folder no longer exists")

        inventory = RepoInventory()

        def relative(path: str | Path) -> str:
            return Path(path).relative_to(self.root_path).as_posix()

        def unreadable(error: OSError) -> None:
            inventory.skipped_files[relative(error.filename)] = "unreadable"

        for root, dirs, files in os.walk(self.root_path, onerror=unreadable):
            kept = []
            for name in sorted(dirs):
                path = Path(root) / name
                if name in self.EXCLUSIONS:
                    inventory.excluded_folders.append(relative(path))
                elif path.is_symlink():
                    inventory.skipped_files[relative(path)] = "link"
                else:
                    kept.append(name)
            dirs[:] = kept

            for name in sorted(files):
                path = Path(root) / name
                reason = self._skip_reason(path)
                if reason:
                    inventory.skipped_files[relative(path)] = reason
                else:
                    inventory.files.append(relative(path))
        return inventory
