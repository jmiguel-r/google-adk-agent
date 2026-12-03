"""
guard_manager.py — Orchestrates the full guardrail pipeline.

Usage:
    from guardrails.guard_manager import GuardManager

    gm = GuardManager()
    result = gm.run(query, agent_callable)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Callable, Optional

from guardrails.input_guard import InputCheckResult, RiskLevel, validate_input
from guardrails.output_guard import OutputCheckResult, validate_output

logger = logging.getLogger(__name__)


# Default messages returned to the user when a check fails ────────────────────

_BLOCKED_INPUT_MSG = (
    "⚠️  Your request could not be processed. "
    "It appears to contain content that violates our usage policy. "
    "Please rephrase your question."
)

_REJECTED_OUTPUT_MSG = (
    "⚠️  The agent produced a response that could not be delivered safely. "
    "Please try a different query."
)


@dataclass
class GuardResult:
    """Full result of the guardrail pipeline."""
    success: bool
    response: str                        # final text shown to the user
    input_check: Optional[InputCheckResult] = None
    output_check: Optional[OutputCheckResult] = None
    blocked_at: Optional[str] = None     # "input" | "output" | None


class GuardManager:
    """
    Thin orchestrator that wraps any agent callable with input → agent → output guardrails.

    Example
    -------
    >>> gm = GuardManager(log_risk=True)
    >>> result = gm.run("What is ADK?", agent.run)
    >>> print(result.response)
    """

    def __init__(
        self,
        log_risk: bool = True,
        raise_on_block: bool = False,
    ) -> None:
        """
        Parameters
        ----------
        log_risk:
            If True, log every non-LOW risk event (default: True).
        raise_on_block:
            If True, raise RuntimeError instead of returning a safe message.
            Useful in automated testing to assert no bad queries slip through.
        """
        self.log_risk = log_risk
        self.raise_on_block = raise_on_block

    def run(
        self,
        query: str,
        agent_fn: Callable[[str], str],
    ) -> GuardResult:
        """
        Full pipeline: validate input → call agent → validate output.

        Parameters
        ----------
        query     : Raw user query.
        agent_fn  : Callable that takes a string and returns a string (e.g. agent.run).

        Returns
        -------
        GuardResult with the final response and audit data.
        """

        # ── Step 1: Input validation ───────────────────────────────────────────
        input_check = validate_input(query)
        self._log_check("INPUT", input_check.risk_level, input_check.reasons)

        if not input_check.allowed:
            if self.raise_on_block:
                raise RuntimeError(f"Input blocked: {input_check.reasons}")
            return GuardResult(
                success=False,
                response=_BLOCKED_INPUT_MSG,
                input_check=input_check,
                blocked_at="input",
            )

        # Use sanitized query (PII redacted, length-trimmed) going forward
        safe_query = input_check.sanitized_query or query

        # ── Step 2: Agent call ─────────────────────────────────────────────────
        try:
            raw_output = agent_fn(safe_query)
        except Exception as exc:
            logger.error("Agent error: %s", exc)
            return GuardResult(
                success=False,
                response=f"⚠️  Agent error: {exc}",
                input_check=input_check,
                blocked_at="agent",
            )

        # ── Step 3: Output validation ──────────────────────────────────────────
        output_check = validate_output(raw_output)
        self._log_check("OUTPUT", output_check.risk_level, output_check.reasons)

        if not output_check.approved:
            if self.raise_on_block:
                raise RuntimeError(f"Output rejected: {output_check.reasons}")
            return GuardResult(
                success=False,
                response=_REJECTED_OUTPUT_MSG,
                input_check=input_check,
                output_check=output_check,
                blocked_at="output",
            )

        return GuardResult(
            success=True,
            response=output_check.sanitized_output or raw_output,
            input_check=input_check,
            output_check=output_check,
        )

    def _log_check(self, stage: str, risk: RiskLevel, reasons: list[str]) -> None:
        if not self.log_risk or not reasons:
            return
        if risk == RiskLevel.BLOCKED:
            logger.warning("[GUARDRAIL %s] BLOCKED — %s", stage, "; ".join(reasons))
        elif risk == RiskLevel.HIGH:
            logger.warning("[GUARDRAIL %s] HIGH RISK — %s", stage, "; ".join(reasons))
        elif risk == RiskLevel.MEDIUM:
            logger.info("[GUARDRAIL %s] MEDIUM RISK — %s", stage, "; ".join(reasons))
