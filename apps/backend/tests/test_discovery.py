from __future__ import annotations

from pathlib import Path

from app.scanners.discovery import discover_files


def test_discovers_text_files_and_reports_skips(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("print('a')\n", encoding="utf-8")
    (tmp_path / "blob.bin").write_bytes(b"\x00\x01")
    (tmp_path / "large.txt").write_text("x" * 2048, encoding="utf-8")
    ignored = tmp_path / "node_modules"
    ignored.mkdir()
    (ignored / "lib.js").write_text("eval(x)\n", encoding="utf-8")

    entries, coverage = discover_files(
        tmp_path, max_file_bytes=1024, max_files=100, max_skip_samples=10
    )

    relatives = {entry.relative for entry in entries}
    assert relatives == {"a.py"}
    assert coverage.skipped_counts == {"binary": 1, "too_large": 1}
    assert "node_modules" in coverage.ignored_directories
    assert coverage.files_discovered == 3
    assert coverage.files_skipped == 2


def test_discovery_is_deterministic(tmp_path: Path) -> None:
    for name in ("c.py", "a.py", "b.py"):
        (tmp_path / name).write_text("x = 1\n", encoding="utf-8")

    entries, _ = discover_files(tmp_path, max_file_bytes=1024, max_files=10)
    assert [entry.relative for entry in entries] == ["a.py", "b.py", "c.py"]


def test_file_limit_marks_coverage_truncated(tmp_path: Path) -> None:
    for index in range(5):
        (tmp_path / f"file{index}.py").write_text("x = 1\n", encoding="utf-8")

    entries, coverage = discover_files(tmp_path, max_file_bytes=1024, max_files=2)
    assert len(entries) == 2
    assert coverage.truncated is True
    assert any("File limit" in note for note in coverage.notes)


def test_single_file_discovery(tmp_path: Path) -> None:
    target = tmp_path / "only.py"
    target.write_text("x = 1\n", encoding="utf-8")
    entries, coverage = discover_files(target, max_file_bytes=1024, max_files=10)
    assert [entry.relative for entry in entries] == ["only.py"]
    assert coverage.files_discovered == 1
