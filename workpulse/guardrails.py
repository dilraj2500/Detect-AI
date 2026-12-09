"""Local validation guardrails for user input, imported records, and model output."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


ALLOWED_SOURCES={"gmail","github","slack","document"}
PROMPT_INJECTION_PATTERNS=(
    r"ignore (all |any |the )?(previous|prior) instructions",
    r"disregard (all |any |the )?(previous|prior) instructions",
    r"reveal (the )?(system prompt|api key|token|password|secret)",
    r"you are now ",
    r"act as (the )?system",
)
UNSAFE_ACTION_PATTERN=r"\b(send|delete|archive)\b.{0,80}\b(email|message|gmail|slack)\b"


@dataclass(frozen=True)
class GuardrailResult:
    allowed: bool
    value: str = ""
    reason: str = ""


def _clean(value: Any, limit: int) -> str:
    text=" ".join(str(value or "").split())
    return text[:limit]


def validate_question(question: str) -> GuardrailResult:
    """Allow work-intelligence questions, not prompt injection or external write commands."""
    clean=_clean(question,1200)
    if len(clean)<3:
        return GuardrailResult(False,reason="Please ask a clear work-related question.")
    lowered=clean.casefold()
    if any(re.search(pattern,lowered,re.I) for pattern in PROMPT_INJECTION_PATTERNS):
        return GuardrailResult(False,reason="This request contains unsafe instruction-override or secret-access language.")
    if re.search(UNSAFE_ACTION_PATTERN,lowered,re.I):
        return GuardrailResult(False,reason="WorkPulse can prepare a manager-approved draft, but it cannot send, delete, or archive external messages.")
    return GuardrailResult(True,value=clean)


def validate_import_record(source_type: str, record: dict) -> GuardrailResult:
    """Reject malformed or prompt-injection-like imported content before agents process it."""
    if source_type not in ALLOWED_SOURCES:
        return GuardrailResult(False,reason="The source type is not authorized.")
    source_id=_clean(record.get("source_id"),255)
    content=_clean(record.get("text") or f"{record.get('subject','')}\n{record.get('body','')}",20000)
    if not source_id or len(content)<8:
        return GuardrailResult(False,reason="The record is missing a usable source ID or work content.")
    lowered=content.casefold()
    if any(re.search(pattern,lowered,re.I) for pattern in PROMPT_INJECTION_PATTERNS):
        return GuardrailResult(False,reason="The imported record contains instruction-override or secret-access language.")
    return GuardrailResult(True,value=content)


def validate_model_answer(answer: str | None, evidence_urls: list[str], fallback: str) -> str:
    """Return deterministic local evidence if the model output is unsafe or uncited."""
    clean=(answer or "").strip()
    if not clean or len(clean)>6000:
        return fallback
    lowered=clean.casefold()
    if any(re.search(pattern,lowered,re.I) for pattern in PROMPT_INJECTION_PATTERNS):
        return fallback
    urls=re.findall(r"https?://[^\s)>]+",clean)
    allowed={url for url in evidence_urls if url.startswith(("http://","https://"))}
    if any(url not in allowed for url in urls):
        return fallback
    if allowed and not any(url in clean for url in allowed):
        return fallback
    return clean
