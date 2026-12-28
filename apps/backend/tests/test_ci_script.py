from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import securebox_ci  # noqa: E402


@pytest.fixture
def vulnerable_repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "app.py").write_text(
        "import subprocess\nAWS_ACCESS_KEY_ID = 'AKIAIOSFODNN7EXAMPLE'\neval(user_input)\n",
        encoding="utf-8",
    )
    return root


def test_cli_fails_on_findings_at_threshold(vulnerable_repo: Path, tmp_path: Path) -> None:
    output = tmp_path / "report.sarif"
    code = securebox_ci.main(
        [
            "--no-package-check",
            "--path",
            str(vulnerable_repo),
            "--format",
            "sarif",
            "--output",
            str(output),
            "--fail-on",
            "critical",
            "--label",
            "ci-test",
        ]
    )
    assert code == 1
    document = json.loads(output.read_text(encoding="utf-8"))
    assert document["version"] == "2.1.0"
    assert document["runs"][0]["results"]
    assert "AKIAIOSFODNN7EXAMPLE" not in output.read_text(encoding="utf-8")


def test_cli_can_pass_when_policy_is_off(vulnerable_repo: Path, tmp_path: Path) -> None:
    output = tmp_path / "report.json"
    code = securebox_ci.main(
        [
            "--no-package-check",
            "--path",
            str(vulnerable_repo),
            "--format",
            "json",
            "--output",
            str(output),
            "--fail-on",
            "none",
        ]
    )
    assert code == 0
    assert json.loads(output.read_text(encoding="utf-8"))["findings"]


def test_cli_baseline_ignores_known_findings(vulnerable_repo: Path, tmp_path: Path) -> None:
    baseline = tmp_path / "base.json"
    securebox_ci.main(
        [
            "--no-package-check",
            "--path",
            str(vulnerable_repo),
            "--format",
            "json",
            "--output",
            str(baseline),
            "--fail-on",
            "none",
        ]
    )
    code = securebox_ci.main(
        [
            "--no-package-check",
            "--path",
            str(vulnerable_repo),
            "--format",
            "markdown",
            "--output",
            str(tmp_path / "head.md"),
            "--baseline",
            str(baseline),
            "--fail-on",
            "high",
        ]
    )
    assert code == 0

    (vulnerable_repo / "extra.py").write_text(
        "import subprocess\nsubprocess.run(cmd, shell=True)\n", encoding="utf-8"
    )
    code = securebox_ci.main(
        [
            "--no-package-check",
            "--path",
            str(vulnerable_repo),
            "--format",
            "json",
            "--output",
            str(tmp_path / "head2.json"),
            "--baseline",
            str(baseline),
            "--fail-on",
            "high",
        ]
    )
    assert code == 1


def test_cli_writes_a_summary_and_rejects_a_bad_baseline(
    vulnerable_repo: Path, tmp_path: Path
) -> None:
    summary = tmp_path / "summary.md"
    securebox_ci.main(
        [
            "--no-package-check",
            "--path",
            str(vulnerable_repo),
            "--format",
            "json",
            "--output",
            str(tmp_path / "report.json"),
            "--summary",
            str(summary),
            "--fail-on",
            "critical",
        ]
    )
    text = summary.read_text(encoding="utf-8")
    assert "## Securebox scan" in text
    assert "critical" in text
    assert "new finding" in text

    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(SystemExit):
        securebox_ci.load_baseline_fingerprints(bad)


def test_cli_missing_target_returns_error_code(tmp_path: Path) -> None:
    assert securebox_ci.main(["--no-package-check", "--path", str(tmp_path / "missing")]) == 2


def test_allowed_paths_are_left_out_and_counted(vulnerable_repo: Path, tmp_path: Path) -> None:
    output, summary = tmp_path / "report.sarif", tmp_path / "summary.md"
    arguments = [
        "--no-package-check",
        "--path",
        str(vulnerable_repo),
        "--output",
        str(output),
        "--summary",
        str(summary),
    ]
    assert securebox_ci.main([*arguments, "--allow", "tests/*"]) == 1
    assert securebox_ci.main([*arguments, "--allow", "app.py"]) == 0
    assert json.loads(output.read_text(encoding="utf-8"))["runs"][0]["results"] == []
    assert "**Left out by --allow:** 2" in summary.read_text(encoding="utf-8")
