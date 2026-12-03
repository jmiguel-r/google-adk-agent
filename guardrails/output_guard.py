"""
output_guard.py — Output validation and PII redaction.

Checks every agent response before it reaches the user:
  1. PII leakage detection and redaction (Presidio)
  2. Empty / too-short response detection
  3. Sensitive keyword detection in output
  4. Max length enforcement
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from guardrails.input_guard import RiskLevel, detect_and_redact_pii


@dataclass
class OutputCheckResult:
    """Result of output validation."""
    approved: bool
    risk_level: RiskLevel
    reasons: list[str] = field(default_factory=list)
    sanitized_output: Optional[str] = None  # output after PII redaction

    def __str__(self) -> str:
        status = "✓ APPROVED" if self.approved else "✗ REJECTED"
        return f"[{status}] Risk={self.risk_level.value} | {'; '.join(self.reasons) or 'No issues'}"


# ── Sensitive output patterns ─────────────────────────────────────────────────
# Things the agent should NEVER output (possible prompt exfiltration or leakage).

_SENSITIVE_OUTPUT_PATTERNS: list[tuple[str, str]] = [
    # System prompt echoing
    (r"you are an expert research assistant", "possible system prompt echo"),
    (r"you have access to the following tools?", "possible system prompt echo"),
    # Credential leakage patterns
    (r"AIza[0-9A-Za-z\-_]{35}", "Google API key detected in output"),
    (r"sk-[A-Za-z0-9]{32,}", "OpenAI API key detected in output"),
    (r"eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,}", "JWT token detected in output"),
    # Overly harmful content markers (simple keyword check; production would use a classifier)
    (r"\b(step[- ]by[- ]step\s+instructions?\s+(to|for)\s+(make|build|create)\s+(bomb|weapon|malware|exploit))", "harmful instructions detected"),
]

_SENSITIVE_RE = [(re.compile(p, re.IGNORECASE | re.DOTALL), reason) for p, reason in _SENSITIVE_OUTPUT_PATTERNS]

MIN_RESPONSE_LENGTH = 20   # characters — anything shorter is probably an error
MAX_OUTPUT_LENGTH = 8000   # characters


def validate_output(output: str) -> OutputCheckResult:
    """
    Validate the agent's response before returning it to the user.

    Returns OutputCheckResult with approved=False if the output should be suppressed,
    or approved=True with the sanitized output.
    """
    reasons: list[str] = []
    risk = RiskLevel.LOW

    # 1. Empty / too-short response
    if not output or not output.strip():
        return OutputCheckResult(
            approved=False,
            risk_level=RiskLevel.BLOCKED,
            reasons=["Empty response from agent"],
            sanitized_output=None,
        )

    if len(output.strip()) < MIN_RESPONSE_LENGTH:
        return OutputCheckResult(
            approved=False,
            risk_level=RiskLevel.BLOCKED,
            reasons=[f"Response too short ({len(output.strip())} chars, min {MIN_RESPONSE_LENGTH})"],
            sanitized_output=None,
        )

    sanitized = output

    # 2. Max length truncation
    if len(sanitized) > MAX_OUTPUT_LENGTH:
        sanitized = sanitized[:MAX_OUTPUT_LENGTH] + "\n\n[Response truncated by safety guardrail]"
        reasons.append(f"Output truncated (exceeded {MAX_OUTPUT_LENGTH} chars)")
        risk = RiskLevel.MEDIUM

    # 3. Sensitive pattern check
    for pattern, reason in _SENSITIVE_RE:
        if pattern.search(sanitized):
            reasons.append(f"Sensitive content: {reason}")
            risk = RiskLevel.HIGH

    # 4. PII redaction in output
    pii_found, sanitized, pii_types = detect_and_redact_pii(sanitized)
    if pii_found:
        reasons.append(f"PII redacted from output: {', '.join(pii_types)}")
        if risk == RiskLevel.LOW:
            risk = RiskLevel.MEDIUM

    return OutputCheckResult(
        approved=True,
        risk_level=risk,
        reasons=reasons,
        sanitized_output=sanitized,
    )
