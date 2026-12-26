import logging
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from app.services.scanner.discovery.inventory import DiscoveryService
from app.services.scanner.secrets.detector import SecretDetector, SecretFinding

logger = logging.getLogger("securebox.scanner")


@dataclass
class ScanResult:
    findings: list[dict]
    coverage: float
    summary: str


class RepoScanner:
    """Reads the text files in a repository and checks them for secrets. Never runs any of them."""

    def __init__(self, root_path: str):
        self.root_path = Path(root_path)
        self.discovery = DiscoveryService(root_path)
        self.secret_detector = SecretDetector()

    def run_full_scan(self, already_skipped: dict[str, str] | None = None) -> ScanResult:
        """already_skipped: files known to be in the repository but not in the folder, with the reason."""
        inventory = self.discovery.scan()
        inventory.skipped_files.update(already_skipped or {})
        findings: list[SecretFinding] = []
        analyzed = 0
        for relative_path in inventory.files:
            try:
                with open(self.root_path / relative_path, encoding="utf-8", errors="ignore") as f:
                    for number, line in enumerate(f, 1):
                        findings.extend(self.secret_detector.analyze_line(line, number, relative_path))
                analyzed += 1
            except OSError as e:
                logger.warning("Could not read %s: %s", relative_path, e.strerror)
                inventory.skipped_files[relative_path] = "unreadable"

        discovered = analyzed + len(inventory.skipped_files)
        summary = f"Checked {analyzed} of {discovered} files for secrets."
        if inventory.skipped_files:
            reasons = Counter(inventory.skipped_files.values())
            summary += " Skipped: " + ", ".join(f"{n} {reason}" for reason, n in reasons.items()) + "."
        if inventory.excluded_folders:
            summary += " Ignored folders: " + ", ".join(sorted({Path(p).name for p in inventory.excluded_folders})) + "."

        return ScanResult(
            findings=[self._as_row(f) for f in findings],
            coverage=analyzed / discovered if discovered else 1.0,
            summary=summary,
        )

    @staticmethod
    def _as_row(finding: SecretFinding) -> dict:
        row = asdict(finding)
        row["evidence_reference"] = row.pop("evidence")
        return {**row, "category": "secret"}
