"""Host adapter injecting settings and local model runtime into Knowledge claim review."""
from typing import Any

from app import hardware, ollama
from app.modules.learning import get_settings as get_learning_settings
from app.modules.knowledge.api.claim_review import (
    CLAIM_REVIEW_PROMPT_VERSION,
    _answer_contains_exact_url,
    estimate_review_prompt_tokens,
    review_answer_claims as _review_answer_claims,
)

_request = ollama._request
detect_hardware = hardware.detect_hardware
runtime_limits = hardware.runtime_limits


def review_answer_claims(
    question: str,
    answer: str,
    sources: list[dict[str, Any]],
    *,
    model_override: str | None = None,
) -> dict[str, Any]:
    return _review_answer_claims(
        question,
        answer,
        sources,
        model_override=model_override,
        settings=get_learning_settings(),
        request=_request,
        runtime_limits=runtime_limits,
        detect_hardware=detect_hardware,
        provider_error=ollama.OllamaError,
    )


__all__ = [
    "CLAIM_REVIEW_PROMPT_VERSION",
    "_answer_contains_exact_url",
    "_request",
    "estimate_review_prompt_tokens",
    "review_answer_claims",
]
