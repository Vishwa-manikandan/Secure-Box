from __future__ import annotations

import pytest

from app.remediation.planner import PATCH_CAUTIONS, Proposal, build_proposal
from app.scanners.patterns import scan_for_patterns


def propose(path: str, text: str) -> Proposal:
    (finding,) = scan_for_patterns(path, text)
    return build_proposal(finding, text)


def test_yaml_load_becomes_safe_load() -> None:
    proposal = propose("load.py", "data = yaml.load(text)\n")
    assert proposal.changes[0].after == "data = yaml.safe_load(text)\n"


@pytest.mark.parametrize(
    "text",
    ["data = yaml.load(text, Loader=yaml.FullLoader)\n", "data = yaml.load(\n    text,\n)\n"],
    ids=["loader-argument", "call-over-lines"],
)
def test_yaml_call_that_the_patch_would_break_is_left_to_a_person(text: str) -> None:
    proposal = propose("load.py", text)
    assert proposal.patch is None
    assert proposal.manual_steps


def test_shell_patch_warns_about_string_commands() -> None:
    proposal = propose("run.py", "subprocess.run(cmd, shell=True)\n")
    assert proposal.patch is not None
    assert PATCH_CAUTIONS["SEC-PY-004"] in proposal.manual_steps
