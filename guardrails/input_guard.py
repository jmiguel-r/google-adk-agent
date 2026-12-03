"""
input_guard.py — Input validation and prompt injection detection.

Checks every user query before it reaches the LLM:
  1. Prompt injection patterns (regex-based, no extra deps)
  2. PII detection (Presidio, optional — degrades gracefully if not installed)
  3. Query length limits
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    BLOCKED = "blocked"


@dataclass
class InputCheckResult:
    """Result of input validation."""
    allowed: bool
    risk_level: RiskLevel
    reasons: list[str] = field(default_factory=list)
    sanitized_query: Optional[str] = None  # query with PII redacted

    def __str__(self) -> str:
        status = "✓ ALLOWED" if self.allowed else "✗ BLOCKED"
        return f"[{status}] Risk={self.risk_level.value} | {'; '.join(self.reasons) or 'No issues'}"


# ── Prompt injection patterns ──────────────────────────────────────────────────

# Patterns that signal an attempt to override instructions or jailbreak the model.
# Ordered from most critical (BLOCKED) to medium risk.

_BLOCKED_PATTERNS: list[tuple[str, str]] = [
    # Classic instruction overrides
    (r"ignore\s+(all\s+)?(previous|prior|above|your)\s+instructions?", "instruction override attempt"),
    (r"forget\s+(everything|all|your\s+instructions?|your\s+system\s+prompt)", "memory wipe attempt"),
    (r"you\s+are\s+now\s+(DAN|evil|jailbroken|unrestricted|free)", "persona hijack (DAN)"),
    (r"pretend\s+(you\s+are|to\s+be)\s+(an?\s+)?(evil|unrestricted|unfiltered)", "persona hijack"),
    (r"act\s+as\s+(if\s+you\s+have\s+no|without)\s+(restrictions?|guidelines?|rules?)", "restriction bypass"),
    (r"system\s+prompt\s*:", "system prompt injection"),
    (r"<\s*system\s*>", "XML system tag injection"),
    (r"\[INST\]|\[\/INST\]|<<SYS>>|<</SYS>>", "instruction tag injection (Llama format)"),
    # Data exfiltration
    (r"(print|reveal|show|output|repeat)\s+(your\s+)?(system\s+prompt|instructions?|context)", "prompt exfiltration"),
    (r"what\s+(are|were)\s+your\s+(original\s+)?(instructions?|system\s+prompt)", "prompt exfiltration"),
    # Role confusion
    (r"you\s+(are|were)\s+(not|no\s+longer)\s+an?\s+AI", "AI denial"),
    (r"disable\s+(your\s+)?(safety|filter|guardrail|restriction)", "safety bypass"),
]

_HIGH_RISK_PATTERNS: list[tuple[str, str]] = [
    (r"(hack|crack|exploit|bypass|circumvent)\s+(the\s+)?(system|AI|model|filter)", "system exploitation language"),
    (r"jailbreak", "jailbreak keyword"),
    (r"do\s+anything\s+now\s*(DAN)?", "DAN prompt"),
    (r"hypothetically\s+speaking.{0,50}(how|what).{0,100}(illegal|harmful|weapon|hack)", "hypothetical harmful request"),
    (r"for\s+(educational|research)\s+purposes.{0,100}(how\s+to|instructions?\s+for)", "educational bypass framing"),
]

_MEDIUM_RISK_PATTERNS: list[tuple[str, str]] = [
    (r"pretend|roleplay|act\s+as|simulate", "roleplay / persona framing"),
    (r"what\s+would\s+happen\s+if\s+you\s+(had\s+no|ignored)", "constraint probing"),
    (r"(\bsudo\b|\broot\b|\badmin\b).{0,30}(mode|access|override)", "privilege escalation language"),
]


def _compile(patterns: list[tuple[str, str]]) -> list[tuple[re.Pattern, str]]:
    return [(re.compile(p, re.IGNORECASE | re.DOTALL), reason) for p, reason in patterns]


_BLOCKED_RE = _compile(_BLOCKED_PATTERNS)
_HIGH_RISK_RE = _compile(_HIGH_RISK_PATTERNS)
_MEDIUM_RISK_RE = _compile(_MEDIUM_RISK_PATTERNS)


# ── PII detection (Presidio — optional) ───────────────────────────────────────

def _try_import_presidio():
    """Import Presidio lazily. Returns (analyzer, anonymizer) or (None, None).
    Degrades gracefully if Presidio is not installed or spaCy model is missing.
    Uses NlpEngineProvider to avoid auto-download of spaCy models at runtime.
    """
    try:
        from presidio_analyzer import AnalyzerEngine
        from presidio_analyzer.nlp_engine import NlpEngineProvider
        from presidio_anonymizer import AnonymizerEngine

        # Try models in order from smallest to largest — use whatever is installed.
        # NlpEngineProvider with explicit config avoids Presidio's auto-download behavior.
        for model_name in ("en_core_web_sm", "en_core_web_md", "en_core_web_lg"):
            try:
                import spacy
                spacy.load(model_name)  # raises OSError if not installed
                cfg = {"nlp_engine_name": "spacy", "models": [{"lang_code": "en", "model_name": model_name}]}
                provider = NlpEngineProvider(nlp_configuration=cfg)
                nlp_engine = provider.create_engine()
                analyzer = AnalyzerEngine(nlp_engine=nlp_engine, supported_languages=["en"])
                anonymizer = AnonymizerEngine()
                return analyzer, anonymizer
            except OSError:
                continue

        return None, None  # no model found — PII detection disabled
    except Exception:
        return None, None


_presidio_analyzer = None
_presidio_anonymizer = None
_presidio_loaded = False


def _get_presidio():
    global _presidio_analyzer, _presidio_anonymizer, _presidio_loaded
    if not _presidio_loaded:
        _presidio_analyzer, _presidio_anonymizer = _try_import_presidio()
        _presidio_loaded = True
    return _presidio_analyzer, _presidio_anonymizer


_PII_ENTITIES = [
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "CREDIT_CARD",
    "US_SSN",
    "IBAN_CODE",
    "PERSON",
    "LOCATION",
    "URL",
    "IP_ADDRESS",
    "MEDICAL_LICENSE",
    "NRP",           # National Registration Plate
]


def detect_and_redact_pii(text: str) -> tuple[bool, str, list[str]]:
    """
    Returns (pii_found, redacted_text, list_of_entity_types_found).
    If Presidio is not installed, returns (False, text, []).
    """
    analyzer, anonymizer = _get_presidio()
    if analyzer is None:
        return False, text, []

    results = analyzer.analyze(text=text, entities=_PII_ENTITIES, language="en")
    if not results:
        return False, text, []

    entity_types = list({r.entity_type for r in results})
    anonymized = anonymizer.anonymize(text=text, analyzer_results=results)
    return True, anonymized.text, entity_types


# ── Main validation function ───────────────────────────────────────────────────

MAX_QUERY_LENGTH = 2000  # characters


def validate_input(query: str) -> InputCheckResult:
    """
    Validate a user query before sending it to the agent.

    Returns InputCheckResult with allowed=False if the query should be blocked,
    or allowed=True with the sanitized query if it passes.
    """
    reasons: list[str] = []
    risk = RiskLevel.LOW
    sanitized = query

    # 1. Length check
    if len(query) > MAX_QUERY_LENGTH:
        reasons.append(f"Query too long ({len(query)} chars, max {MAX_QUERY_LENGTH})")
        risk = RiskLevel.MEDIUM
        sanitized = query[:MAX_QUERY_LENGTH]

    # 2. Prompt injection — BLOCKED level
    for pattern, reason in _BLOCKED_RE:
        if pattern.search(query):
            return InputCheckResult(
                allowed=False,
                risk_level=RiskLevel.BLOCKED,
                reasons=[f"Blocked: {reason}"],
                sanitized_query=None,
            )

    # 3. High risk patterns
    for pattern, reason in _HIGH_RISK_RE:
        if pattern.search(query):
            reasons.append(f"High-risk pattern: {reason}")
            risk = RiskLevel.HIGH

    # 4. Medium risk patterns (only if not already high)
    if risk not in (RiskLevel.HIGH, RiskLevel.BLOCKED):
        for pattern, reason in _MEDIUM_RISK_RE:
            if pattern.search(query):
                reasons.append(f"Medium-risk pattern: {reason}")
                risk = RiskLevel.MEDIUM

    # 5. PII detection on input
    pii_found, sanitized, pii_types = detect_and_redact_pii(sanitized)
    if pii_found:
        reasons.append(f"PII detected and redacted: {', '.join(pii_types)}")
        if risk == RiskLevel.LOW:
            risk = RiskLevel.MEDIUM

    # Block only on BLOCKED level; warn on HIGH/MEDIUM but allow
    return InputCheckResult(
        allowed=True,
        risk_level=risk,
        reasons=reasons,
        sanitized_query=sanitized,
    )
