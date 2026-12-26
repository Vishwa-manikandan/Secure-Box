import tarfile
from pathlib import Path

from app.integrations.github.client import GitHubError
from app.services.scanner.discovery.inventory import DiscoveryService

MAX_UNPACKED_BYTES = 2 * 1024 * 1024 * 1024
MAX_ENTRIES = 200_000


def unpack(archive: Path, destination: Path) -> dict[str, str]:
    """Unpack a repository's regular files. Returns what was left out: relative path -> reason.

    The archive is untrusted. Links are not created, the "data" filter refuses paths that
    leave the destination, and the limits stop archives built to fill the disk.
    """
    skipped: dict[str, str] = {}
    total = 0
    try:
        with tarfile.open(archive, "r|gz") as tar:
            for count, member in enumerate(tar, 1):
                total += member.size
                if total > MAX_UNPACKED_BYTES or count > MAX_ENTRIES:
                    raise GitHubError("This repository is too large to scan once unpacked")
                # GitHub puts everything in one folder named after the commit.
                _, _, path = member.name.partition("/")
                if not path or member.isdir():
                    continue
                if member.issym() or member.islnk():
                    skipped[path] = "link"
                elif not member.isreg():
                    skipped[path] = "special file"
                elif member.size > DiscoveryService.MAX_FILE_BYTES:
                    skipped[path] = "over 5 MB"
                else:
                    member.name = path
                    tar.extract(member, destination, filter="data")
    except (tarfile.TarError, EOFError, OSError) as e:
        raise GitHubError("The download from GitHub could not be unpacked") from e
    return skipped


def missing_from_download(tree: dict[str, str], root: Path, skipped: dict[str, str]) -> dict[str, str]:
    """A repository can ask GitHub to leave files out of downloads, so compare with the commit itself."""
    missing = {}
    for path, kind in tree.items():
        if kind == "commit":
            missing[path] = "submodule"
        elif path not in skipped and not (root / path).is_file():
            missing[path] = "left out of GitHub's download"
    return missing
