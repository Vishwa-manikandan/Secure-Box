from __future__ import annotations

from app.scanners.patterns import scan_for_patterns


def rule_ids(path: str, text: str) -> set[str]:
    return {finding.rule_id for finding in scan_for_patterns(path, text)}


def test_python_rule_detected() -> None:
    assert "SEC-PY-001" in rule_ids("app.py", "result = eval(user_input)\n")


def test_python_rules_do_not_run_on_markdown() -> None:
    assert rule_ids("README.md", "result = eval(user_input)\n") == set()


def test_shell_true_detected() -> None:
    assert "SEC-PY-004" in rule_ids("run.py", "subprocess.run(cmd, shell=True)\n")


def test_yaml_safe_loader_is_not_flagged() -> None:
    assert "SEC-PY-006" not in rule_ids(
        "load.py", "data = yaml.load(text, Loader=yaml.SafeLoader)\n"
    )
    assert "SEC-PY-006" in rule_ids("load.py", "data = yaml.load(text)\n")


def test_javascript_rules_apply_to_tsx() -> None:
    ids = rule_ids("view.tsx", "el.innerHTML = payload\n")
    assert "SEC-JS-005" in ids


def test_sql_string_formatting_detected() -> None:
    assert "SEC-PY-009" in rule_ids(
        "db.py", 'cursor.execute(f"SELECT * FROM users WHERE id = {user_id}")\n'
    )


def test_pattern_reports_line_and_column() -> None:
    findings = scan_for_patterns("app.py", "x = 1\ny = eval(payload)\n")
    assert len(findings) == 1
    assert findings[0].line == 2
    assert findings[0].column == 5


def test_findings_have_stable_fingerprints() -> None:
    first = scan_for_patterns("app.py", "eval(payload)\n")
    second = scan_for_patterns("app.py", "eval(payload)\n")
    assert first[0].fingerprint == second[0].fingerprint


def test_python_comments_are_not_flagged() -> None:
    assert rule_ids("run.py", "# never use shell=True here\n") == set()
    assert rule_ids("run.py", "x = 1  # eval(value) was removed\n") == set()


def test_code_beside_a_comment_or_hash_string_is_still_flagged() -> None:
    assert "SEC-PY-004" in rule_ids("run.py", "run(cmd, shell=True)  # trusted\n")
    assert "SEC-PY-001" in rule_ids("run.py", 'x = "# text"; eval(value)\n')
    assert "SEC-PY-001" in rule_ids("broken.py", "x = (\n# eval(value)\n")


def test_javascript_line_comments_are_not_flagged() -> None:
    assert rule_ids("view.ts", "  // el.innerHTML = value\n") == set()
    assert "SEC-JS-005" in rule_ids("view.ts", "/*\n// */ el.innerHTML = value\n")
    assert "SEC-JS-005" in rule_ids("view.ts", "el.innerHTML = value // fine\n")
