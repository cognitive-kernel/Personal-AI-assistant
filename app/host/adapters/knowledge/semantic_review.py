"""Host adapter for the portable Knowledge semantic-review contract."""
from __future__ import annotations

from typing import Any

from .... import ollama
from ....db import get_settings
from ....modules.knowledge import semantic_review as _semantic_review

RUBRIC_VERSION = _semantic_review.RUBRIC_VERSION
VERDICTS = _semantic_review.VERDICTS
_REQUIRED_CHECKS = _semantic_review._REQUIRED_CHECKS
ReviewDecision = _semantic_review.ReviewDecision
ModelIdentityUnavailable = _semantic_review.ModelIdentityUnavailable
adjudicate_assessment = _semantic_review.adjudicate_assessment
extract_url_version = _semantic_review.extract_url_version
versions_compatible = _semantic_review.versions_compatible


def _model_identity(purpose: str, model: str, settings: dict[str, Any]) -> dict[str, Any]:
    try:
        return ollama.model_identity(purpose, model, settings=settings)
    except ollama.OllamaError as exc:
        if purpose == "factual_review":
            raise
        raise ModelIdentityUnavailable(type(exc).__name__) from exc


def review_claim_against_source(**kwargs: Any) -> ReviewDecision:
    """Inject current Host settings and Ollama ports into Knowledge's pure contract."""
    return _semantic_review.review_claim_against_source(
        **kwargs,
        get_settings=get_settings,
        model_identity=_model_identity,
        model_chat=ollama.chat,
    )


__all__ = [
    "RUBRIC_VERSION", "VERDICTS", "ReviewDecision", "ModelIdentityUnavailable",
    "adjudicate_assessment", "extract_url_version", "versions_compatible",
    "review_claim_against_source",
]
