"""Host composition adapter for Knowledge's portable factual-verification service."""
from __future__ import annotations
from contextlib import contextmanager
from typing import Any, Callable
from .... import factual_semantic_review, sandbox_consent, sandbox_tasks, web_sources
from ....db import learning_connection
from ....modules.knowledge.services.verification import (
    build_handler as _portable_build_handler, get_verification_candidate,
    _verify_live_source_excerpt as _portable_verify_live_source_excerpt,
)
from ....modules.knowledge.domain.verification import (
    bounded_summary_json as _bounded_summary_json, runtime_version as _runtime_version,
    validate_domain_test_harness as _validate_domain_test_harness, validate_test_harness,
    wrapped_harness as _wrapped_harness,
)
FACTUAL_VERIFY_TASK_TYPE = "factual.verify_claim"


def _verify_live_source_excerpt(source_url: str, stored_excerpt: str) -> str:
    return _portable_verify_live_source_excerpt(
        source_url, stored_excerpt, web_sources.fetch_public_document
    )


@contextmanager
def _task_mutation_guard(context: Any, payload: dict[str, Any]):
    with learning_connection() as task_connection:
        task_connection.execute("BEGIN IMMEDIATE")
        context.assert_current(task_connection, expected_task_type=FACTUAL_VERIFY_TASK_TYPE, expected_payload=payload)
        yield task_connection


def _build_handler(sandbox_handler: Callable):
    return _portable_build_handler(
        sandbox_handler, task_mutation_guard=_task_mutation_guard,
        sandbox_consent_enabled=sandbox_consent.is_enabled,
        fetch_public_document=web_sources.fetch_public_document,
        review_claim_against_source=factual_semantic_review.review_claim_against_source,
        verify_live_source_excerpt=_verify_live_source_excerpt,
    )


def handler_from_environment(sandbox_handler=None):
    if sandbox_handler is None:
        sandbox_handler = sandbox_tasks.handler_from_environment(allow_language_runners=True)
    return _build_handler(sandbox_handler) if sandbox_handler is not None else None
