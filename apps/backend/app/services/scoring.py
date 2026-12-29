"""The security score of a scan, 0 to 100."""

from __future__ import annotations

# How much one open finding lowers a repository's score. A penalty of
# HALF_SCORE_PENALTY halves it, so the score falls quickly at first and never
# hides the difference between bad and worse by sticking at zero.
PENALTY = {"critical": 40, "high": 15, "medium": 5, "low": 1, "info": 0}
HALF_SCORE_PENALTY = 60


def security_score(counts: dict[str, int]) -> int:
    penalty = sum(PENALTY.get(severity, 0) * count for severity, count in counts.items())
    return round(100 * HALF_SCORE_PENALTY / (HALF_SCORE_PENALTY + penalty))
