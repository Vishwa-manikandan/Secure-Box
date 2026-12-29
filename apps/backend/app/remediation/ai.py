"""Optional AI explanation through an OpenAI-compatible chat endpoint.

Only redacted finding metadata and the redacted evidence snippet leave the
process. Full source files are never sent. Any failure falls back to the
deterministic explanation.
"""

from __future__ import annotations

import json
import logging

import httpx

from app.core.config import Settings
from app.core.logging import redact_text
from app.db.models import Finding

logger = logging.getLogger(__name__)

MAX_EXPLANATION = 4000
MAX_REQUEST_SECONDS = 60.0

SYSTEM_PROMPT = (
    "You are a security engineer. Explain the finding briefly and concretely for a "
    'developer. Reply with JSON only: {"explanation": "...", "impact": "..."}. '
    "Do not repeat any credential value."
)


class AIExplainer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def enabled(self) -> bool:
        return bool(
            self.settings.ai_enabled
            and self.settings.ai_api_key is not None
            and self.settings.ai_model
            and self.settings.ai_base_url
        )

    def explain(self, finding: Finding) -> tuple[str, str] | None:
        api_key = self.settings.ai_api_key
        if not self.enabled or api_key is None:
            return None
        payload = {
            "model": self.settings.ai_model,
            "temperature": 0.2,
            "max_tokens": 500,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": self._prompt(finding)},
            ],
        }
        try:
            response = httpx.post(
                f"{self.settings.ai_base_url.rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key.get_secret_value()}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=min(self.settings.ai_timeout_seconds, MAX_REQUEST_SECONDS),
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            logger.warning(
                "remediation.ai_failed",
                extra={"context": {"rule_id": finding.rule_id, "error": type(exc).__name__}},
            )
            return None

        return self._parse(str(content), finding)

    def _prompt(self, finding: Finding) -> str:
        return (
            f"Rule: {finding.rule_id}\nTitle: {finding.title}\n"
            f"Severity: {finding.severity}\nCategory: {finding.category}\n"
            f"Location: {finding.path}:{finding.line}:{finding.column}\n"
            f"Redacted evidence: {finding.snippet}\n"
            f"Recommended action: {finding.remediation}"
        )

    @staticmethod
    def _parse(content: str, finding: Finding) -> tuple[str, str]:
        text = content.strip()
        if text.startswith("```"):
            text = text.strip("`")
            if text.lower().startswith("json"):
                text = text[4:]
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if isinstance(data, dict) and isinstance(data.get("explanation"), str):
            explanation = redact_text(data["explanation"])[:MAX_EXPLANATION]
            impact = redact_text(str(data.get("impact", "")))[:MAX_EXPLANATION]
            if explanation.strip():
                return explanation, impact
        fallback_impact = (
            "Review the finding at "
            f"{finding.path}:{finding.line}:{finding.column} before you apply a fix."
        )
        return redact_text(text)[:MAX_EXPLANATION], fallback_impact
