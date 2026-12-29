"""Remediation engine: explain, propose, apply in isolation, verify, roll back."""

from app.remediation.ai import AIExplainer
from app.remediation.planner import FileChange, Proposal, build_proposal
from app.remediation.workspace import apply_changes, prepare_workspace, restore_changes

__all__ = [
    "AIExplainer",
    "FileChange",
    "Proposal",
    "apply_changes",
    "build_proposal",
    "prepare_workspace",
    "restore_changes",
]
