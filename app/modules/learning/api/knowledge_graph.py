"""Public Learning knowledge-graph API and versioned task handler."""
from __future__ import annotations

from typing import Any

from ..application import knowledge_graph as _implementation

KNOWLEDGE_GRAPH_REVIEW_TASK_TYPE = "learning.review_graph_edge"

# Compatibility reference for Host adapters that inject the module-owned service.
learning_knowledge_graph = _implementation


def propose_edge(*args: Any, **kwargs: Any):
    return _implementation.propose_edge(*args, **kwargs)


def review_edge(*args: Any, **kwargs: Any):
    return _implementation.review_edge(*args, **kwargs)


def get_graph_context_for_topic(*args: Any, **kwargs: Any):
    return _implementation.get_graph_context_for_topic(*args, **kwargs)


def handle_review_graph_edge(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    context: Any,
) -> dict[str, Any]:
    allowed = {"edge_id", "source_sha256"}
    if not isinstance(payload, dict) or set(payload) != allowed:
        raise ValueError("Knowledge graph review payload has an unsupported schema.")
    edge_id = payload.get("edge_id")
    source_hash = payload.get("source_sha256")
    if isinstance(edge_id, bool) or not isinstance(edge_id, int) or edge_id < 1:
        raise ValueError("edge_id must be a positive integer.")
    if not isinstance(source_hash, str) or len(source_hash) != 64:
        raise ValueError("source_sha256 must be a SHA-256 digest.")
    context.checkpoint({"stage": "graph_edge_review_started", "edge_id": edge_id})
    result = review_edge(
        edge_id,
        expected_source_sha256=source_hash,
        context=context,
        expected_task_type=KNOWLEDGE_GRAPH_REVIEW_TASK_TYPE,
        expected_payload=payload,
    )
    context.checkpoint({
        "stage": "graph_edge_review_finished",
        "edge_id": edge_id,
        "status": result["status"],
    })
    return result


__all__ = [
    "KNOWLEDGE_GRAPH_REVIEW_TASK_TYPE",
    "learning_knowledge_graph",
    "propose_edge",
    "review_edge",
    "get_graph_context_for_topic",
    "handle_review_graph_edge",
]
