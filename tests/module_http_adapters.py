"""Deterministic in-process adapters for tests of versioned module HTTP clients."""
from __future__ import annotations

from typing import Any


def bridge_learning_knowledge(monkeypatch: Any, learning_module: Any) -> None:
    """Route Learning's HTTP client through the real Knowledge API handlers."""
    from app.host.adapters.factual_verification_routes import router
    from app.modules.knowledge.api.factual_routes import (
        FactualKnowledgeRetrievalRequest,
        FactualReviewedClaimsPersistRequest,
    )

    def persist_reviewed_claims(**payload: Any) -> int:
        request = FactualReviewedClaimsPersistRequest(
            contract_version=1,
            **payload,
        )
        response = router.persist_reviewed_factual_claims(request)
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
        response = router.retrieve_verified_factual_knowledge(request)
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
