from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.errors import RemediationError
from app.main import create_app
from app.remediation.planner import FileChange, text_digest
from app.remediation.workspace import apply_changes, prepare_workspace
from tests.conftest import SignedInClient


def _scan_client(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> tuple[TestClient, Settings]:
    settings = make_settings(workspace_root=tmp_path / "workspaces")
    return SignedInClient(create_app(settings)), settings


def _repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "app.py").write_text(
        "import subprocess\n\ndef run(cmd):\n    return subprocess.run(cmd, shell=True)\n",
        encoding="utf-8",
    )
    return root


def _two_line_repo(tmp_path: Path) -> Path:
    root = tmp_path / "two"
    root.mkdir()
    (root / "app.py").write_text(
        "import subprocess\n"
        "\n"
        "def first(cmd):\n"
        "    return subprocess.run(cmd, shell=True)\n"
        "\n"
        "def second(cmd):\n"
        "    return subprocess.run(cmd, shell=True)\n",
        encoding="utf-8",
    )
    return root


def _scan(client: TestClient, target: Path) -> dict:
    response = client.post("/api/v1/scans", params={"wait": "true"}, json={"target": str(target)})
    assert response.status_code == 201, response.text
    return response.json()


def _finding(scan: dict, rule_id: str, line: int | None = None) -> dict:
    matches = [f for f in scan["findings"] if f["rule_id"] == rule_id]
    if line is not None:
        matches = [f for f in matches if f["line"] == line]
    assert matches, f"no {rule_id} finding at line {line}"
    return matches[0]


def _propose(client: TestClient, scan: dict, finding: dict) -> dict:
    response = client.post(
        "/api/v1/remediations",
        json={"scan_id": scan["id"], "fingerprint": finding["fingerprint"]},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_propose_explains_and_generates_reviewable_diff(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    client, _settings = _scan_client(make_settings, tmp_path)
    with client:
        scan = _scan(client, _repo(tmp_path))
        finding = _finding(scan, "SEC-PY-004")
        body = _propose(client, scan, finding)

    assert body["status"] == "proposed"
    assert body["rule_id"] == "SEC-PY-004"
    assert body["generated_by"] == "rule-engine"
    assert body["explanation"]
    assert body["impact"]
    assert body["manual_steps"]
    patch = body["patch"]
    assert patch
    assert "a/app.py" in patch and "b/app.py" in patch
    assert "-    return subprocess.run(cmd, shell=True)" in patch
    assert "+    return subprocess.run(cmd, shell=False)" in patch
    assert body["verification"] == {}
    assert body["approved_at"] is None


def test_manual_only_finding_has_no_patch_and_cannot_be_approved(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    root = tmp_path / "manual"
    root.mkdir()
    (root / "app.py").write_text("eval(user_input)\n", encoding="utf-8")
    client, _settings = _scan_client(make_settings, tmp_path)
    with client:
        scan = _scan(client, root)
        body = _propose(client, scan, _finding(scan, "SEC-PY-001"))

        assert body["patch"] is None
        assert body["manual_steps"]
        assert "No safe automatic patch exists" in body["explanation"]
        response = client.post(f"/api/v1/remediations/{body['id']}/approve")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_remediation_state"


def test_secret_finding_never_puts_raw_value_in_patch(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    root = tmp_path / "secret"
    root.mkdir()
    (root / "config.py").write_text(
        "AWS_ACCESS_KEY_ID = 'AKIAIOSFODNN7EXAMPLE'\n", encoding="utf-8"
    )
    client, _settings = _scan_client(make_settings, tmp_path)
    with client:
        scan = _scan(client, root)
        body = _propose(client, scan, _finding(scan, "SECRET-AWS-ACCESS-KEY"))

    assert body["patch"] is None
    assert "AKIAIOSFODNN7EXAMPLE" not in str(body)
    assert any("rotate" in step.lower() for step in body["manual_steps"])


def test_duplicate_proposal_is_rejected(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    client, _settings = _scan_client(make_settings, tmp_path)
    with client:
        scan = _scan(client, _repo(tmp_path))
        finding = _finding(scan, "SEC-PY-004")
        _propose(client, scan, finding)
        response = client.post(
            "/api/v1/remediations",
            json={"scan_id": scan["id"], "fingerprint": finding["fingerprint"]},
        )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "duplicate_remediation"


def test_apply_requires_approval(make_settings: Callable[..., Settings], tmp_path: Path) -> None:
    client, _settings = _scan_client(make_settings, tmp_path)
    with client:
        scan = _scan(client, _repo(tmp_path))
        body = _propose(client, scan, _finding(scan, "SEC-PY-004"))
        response = client.post(f"/api/v1/remediations/{body['id']}/apply")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_remediation_state"


def test_approved_patch_applies_in_workspace_and_verifies(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    repo = _repo(tmp_path)
    client, settings = _scan_client(make_settings, tmp_path)
    with client:
        scan = _scan(client, repo)
        body = _propose(client, scan, _finding(scan, "SEC-PY-004"))

        approved = client.post(f"/api/v1/remediations/{body['id']}/approve")
        assert approved.status_code == 200, approved.text
        assert approved.json()["status"] == "approved"
        assert approved.json()["approved_at"] is not None

        applied = client.post(f"/api/v1/remediations/{body['id']}/apply")
        assert applied.status_code == 200, applied.text
        result = applied.json()

    assert result["status"] == "verified"
    assert result["applied_at"] is not None
    assert result["verified_at"] is not None
    assert result["verification"]["passed"] is True
    assert result["verification"]["remainingFindings"] == []
    assert result["verification"]["rescannedFiles"] == ["app.py"]
    assert result["verification"]["testsRun"] is False

    workspace = settings.resolved_workspace_root / result["id"] / "repo"
    assert workspace.is_relative_to(tmp_path)
    patched = (workspace / "app.py").read_text(encoding="utf-8")
    assert "shell=False" in patched
    # The real repository is never touched.
    assert "shell=True" in (repo / "app.py").read_text(encoding="utf-8")


def test_rollback_restores_original_file_content(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    client, settings = _scan_client(make_settings, tmp_path)
    with client:
        scan = _scan(client, _repo(tmp_path))
        body = _propose(client, scan, _finding(scan, "SEC-PY-004"))
        client.post(f"/api/v1/remediations/{body['id']}/approve")
        applied = client.post(f"/api/v1/remediations/{body['id']}/apply").json()
        workspace = settings.resolved_workspace_root / applied["id"] / "repo"

        rolled = client.post(f"/api/v1/remediations/{body['id']}/rollback")
        assert rolled.status_code == 200, rolled.text
        result = rolled.json()

    assert result["status"] == "rolled_back"
    assert result["rolled_back_at"] is not None
    restored = (workspace / "app.py").read_text(encoding="utf-8")
    assert "shell=True" in restored
    assert "shell=False" not in restored


def test_failed_rescan_restores_files_and_marks_rolled_back(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    repo = _two_line_repo(tmp_path)
    client, settings = _scan_client(make_settings, tmp_path)
    with client:
        scan = _scan(client, repo)
        finding = _finding(scan, "SEC-PY-004", line=4)
        body = _propose(client, scan, finding)
        client.post(f"/api/v1/remediations/{body['id']}/approve")
        result = client.post(f"/api/v1/remediations/{body['id']}/apply").json()

    assert result["status"] == "rolled_back"
    assert result["error"]
    assert result["verification"]["passed"] is False
    assert result["verification"]["remainingFindings"]
    workspace = settings.resolved_workspace_root / result["id"] / "repo"
    text = (workspace / "app.py").read_text(encoding="utf-8")
    assert text.count("shell=True") == 2


def test_configured_test_command_runs_in_workspace(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    settings = make_settings(
        workspace_root=tmp_path / "workspaces",
        remediation_test_command=[sys.executable, "-c", "print('ok')"],
    )
    with SignedInClient(create_app(settings)) as client:
        scan = _scan(client, _repo(tmp_path))
        body = _propose(client, scan, _finding(scan, "SEC-PY-004"))
        client.post(f"/api/v1/remediations/{body['id']}/approve")
        result = client.post(f"/api/v1/remediations/{body['id']}/apply").json()

    assert result["status"] == "verified"
    assert result["verification"]["testsRun"] is True
    assert result["verification"]["testExitCode"] == 0
    assert "ok" in result["verification"]["testOutput"]


def test_failing_test_command_triggers_rollback(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    settings = make_settings(
        workspace_root=tmp_path / "workspaces",
        remediation_test_command=[sys.executable, "-c", "raise SystemExit(3)"],
    )
    with SignedInClient(create_app(settings)) as client:
        scan = _scan(client, _repo(tmp_path))
        body = _propose(client, scan, _finding(scan, "SEC-PY-004"))
        client.post(f"/api/v1/remediations/{body['id']}/approve")
        result = client.post(f"/api/v1/remediations/{body['id']}/apply").json()

    assert result["status"] == "rolled_back"
    assert result["verification"]["testExitCode"] == 3


def test_missing_scan_or_finding_returns_404(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    client, _settings = _scan_client(make_settings, tmp_path)
    with client:
        missing_scan = client.post(
            "/api/v1/remediations", json={"scan_id": "nope", "fingerprint": "abc"}
        )
        scan = _scan(client, _repo(tmp_path))
        missing_finding = client.post(
            "/api/v1/remediations",
            json={"scan_id": scan["id"], "fingerprint": "does-not-exist"},
        )
        missing_record = client.get("/api/v1/remediations/nope")
    assert missing_scan.status_code == 404
    assert missing_finding.status_code == 404
    assert missing_finding.json()["error"]["code"] == "finding_not_found"
    assert missing_record.status_code == 404


def test_history_filters_by_scan(make_settings: Callable[..., Settings], tmp_path: Path) -> None:
    client, _settings = _scan_client(make_settings, tmp_path)
    with client:
        scan = _scan(client, _repo(tmp_path))
        _propose(client, scan, _finding(scan, "SEC-PY-004"))
        listed = client.get(f"/api/v1/remediations?scan_id={scan['id']}").json()
        empty = client.get("/api/v1/remediations?scan_id=other").json()

    assert listed["total"] == 1
    assert listed["items"][0]["scan_id"] == scan["id"]
    assert empty["total"] == 0


def test_workspace_rejects_path_escape_and_changed_content(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "app.py").write_text("x = 1\n", encoding="utf-8")
    repo = prepare_workspace(
        source,
        tmp_path / "workspaces",
        "ws-1",
        max_files=10,
        max_bytes=10_000,
    )

    escape = FileChange("../outside.py", 1, "", "x", text_digest(""))
    try:
        apply_changes(repo, (escape,))
    except RemediationError:
        pass
    else:  # pragma: no cover - defensive
        raise AssertionError("path escape was not rejected")

    changed = FileChange("app.py", 1, "x = 2\n", "x = 3\n", text_digest("x = 2\n"))
    try:
        apply_changes(repo, (changed,))
    except RemediationError:
        pass
    else:  # pragma: no cover - defensive
        raise AssertionError("stale content was not rejected")
    assert (repo / "app.py").read_text(encoding="utf-8") == "x = 1\n"


def test_patch_context_never_shows_a_neighbouring_secret(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    root = tmp_path / "mixed"
    root.mkdir()
    (root / "app.py").write_text(
        "import subprocess\n"
        "AWS_ACCESS_KEY_ID = 'AKIAIOSFODNN7EXAMPLE'\n"
        "subprocess.run(cmd, shell=True)\n"
        "print('done')\n",
        encoding="utf-8",
    )
    client, settings = _scan_client(make_settings, tmp_path)
    with client:
        scan = _scan(client, root)
        body = _propose(client, scan, _finding(scan, "SEC-PY-004"))
        assert body["patch"]
        assert "shell=False" in body["patch"]
        assert "AKIA" not in str(body)

        client.post(f"/api/v1/remediations/{body['id']}/approve")
        result = client.post(f"/api/v1/remediations/{body['id']}/apply").json()
        assert result["status"] == "verified"

    database_file = Path(settings.database_url.split("///", 1)[1])
    assert b"AKIAIOSFODNN7EXAMPLE" not in database_file.read_bytes()


def test_line_that_also_holds_a_secret_gets_manual_steps_only(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    root = tmp_path / "same-line"
    root.mkdir()
    (root / "app.py").write_text(
        "requests.get(url, headers={'k': 'AKIAIOSFODNN7EXAMPLE'}, verify=False)\n",
        encoding="utf-8",
    )
    client, _ = _scan_client(make_settings, tmp_path)
    with client:
        scan = _scan(client, root)
        body = _propose(client, scan, _finding(scan, "SEC-PY-007"))
    assert body["patch"] is None
    assert body["manual_steps"]


def test_windows_line_endings_survive_a_fix_and_rollback(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    root = tmp_path / "crlf"
    root.mkdir()
    original = b"import subprocess\r\nsubprocess.run(cmd, shell=True)\r\n# caf\xe9\r\n"
    (root / "app.py").write_bytes(original)
    client, settings = _scan_client(make_settings, tmp_path)
    with client:
        scan = _scan(client, root)
        body = _propose(client, scan, _finding(scan, "SEC-PY-004"))
        client.post(f"/api/v1/remediations/{body['id']}/approve")
        assert client.post(f"/api/v1/remediations/{body['id']}/apply").json()["status"] == (
            "verified"
        )
        copy = settings.resolved_workspace_root / body["id"] / "repo" / "app.py"
        assert copy.read_bytes() == original.replace(b"shell=True", b"shell=False")
        client.post(f"/api/v1/remediations/{body['id']}/rollback")
        assert copy.read_bytes() == original


def test_rolled_back_fix_can_be_proposed_again(
    make_settings: Callable[..., Settings], tmp_path: Path
) -> None:
    client, _ = _scan_client(make_settings, tmp_path)
    with client:
        scan = _scan(client, _repo(tmp_path))
        finding = _finding(scan, "SEC-PY-004")
        body = _propose(client, scan, finding)
        client.post(f"/api/v1/remediations/{body['id']}/approve")
        client.post(f"/api/v1/remediations/{body['id']}/apply")
        client.post(f"/api/v1/remediations/{body['id']}/rollback")
        assert _propose(client, scan, finding)["id"] != body["id"]
