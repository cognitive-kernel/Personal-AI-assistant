"""Deterministic in-process adapters for tests of versioned module HTTP clients."""
from __future__ import annotations

from typing import Any


def bridge_learning_knowledge(monkeypatch: Any, learning_module: Any) -> None:
    """Route Learning's HTTP client through the real Knowledge API handlers."""
    from app.modules.knowledge.api import factual_routes as knowledge_routes
    from app.modules.knowledge.api.factual_routes import (
        FactualKnowledgeRetrievalRequest,
        FactualReviewedClaimsPersistRequest,
    )

    def persist_reviewed_claims(**payload: Any) -> int:
        request = FactualReviewedClaimsPersistRequest(
            contract_version=1,
            **payload,
        )
        response = knowledge_routes.persist_reviewed_factual_claims(request)
        return int(response["persisted_claim_count"])

    def retrieve_factual_knowledge(
        query: str,
        *,
        domain: str,
        environment_name: str,
        environment_version: str,
    ) -> list[dict[str, Any]]:
        request = FactualKnowledgeRetrievalRequest(
            contract_version=1,
            query=query,
            domain=domain,
            environment_name=environment_name,
            environment_version=environment_version,
        )
        response = knowledge_routes.retrieve_verified_factual_knowledge(request)
        return list(response.get("items", []))

    monkeypatch.setattr(
        learning_module.knowledge_client,
        "persist_reviewed_claims",
        persist_reviewed_claims,
    )
    monkeypatch.setattr(
        learning_module.knowledge_client,
        "retrieve_factual_knowledge",
        retrieve_factual_knowledge,
    )


def bridge_learning_experience(monkeypatch: Any) -> None:
    """Route Learning warning writes through the real Experience v1 handler in-process.

    Worker unit tests use lightweight fake TaskContexts. Lease fencing itself is
    exercised against the real Task Runtime in test_experience_routes.py.
    """
    from app.modules.experience.api import routes as experience_routes
    from app.modules.experience.api.routes import FailureWarningRequest
    from app.modules.learning.infrastructure import experience_client

    def create_warning(**payload: Any) -> dict[str, Any]:
        payload.pop("task_contract", None)
        request = FailureWarningRequest(contract_version=1, task=None, **payload)
        return experience_routes.create_failure_warning(request)

    monkeypatch.setattr(experience_client, "record_failure_warning", create_warning)
