from __future__ import annotations

import pytest
from fastapi import HTTPException

from learning_module.api.candidates import (
    ChatCandidateContextRequest,
    ChatCandidateRequest,
    create_router,
)


def _request():
    return ChatCandidateRequest(
        version=1, conversation_id=1, message_id=2, user_message_id=1,
        task_id=None, user_query="Explain module isolation",
        answer="Each module owns its implementation.", created_at="2026-12-03T10:00:00Z",
    )


def test_learning_api_exposes_versioned_candidate_boundaries():
    router = create_router(require_client=lambda: None, token_provider=lambda: None)
    routes = {(route.path, tuple(sorted(route.methods or []))) for route in router.routes}
    assert ("/api/learning/v1/chat-candidates", ("POST",)) in routes
    assert ("/api/learning/v1/chat-candidate-context", ("POST",)) in routes


def test_learning_api_stores_candidate_when_learning_is_active(tmp_path, monkeypatch):
    monkeypatch.setenv("LEARNING_MODULE_DB_PATH", str(tmp_path / "learning.sqlite3"))
    router = create_router(require_client=lambda: None, token_provider=lambda: None)
    route = next(route for route in router.routes if route.path.endswith("/chat-candidates"))
    result = route.endpoint(_request(), x_contract_version="1", authorization=None)
    assert result["contract_version"] == 1
    assert result["stored"] is True
    assert result["trust"] == "unverified"
    assert result["candidate_id"] > 0


def test_learning_api_returns_unverified_context_for_programming(tmp_path, monkeypatch):
    from learning_module.application import candidates

    monkeypatch.setenv("LEARNING_MODULE_DB_PATH", str(tmp_path / "learning.sqlite3"))
    candidates.capture_chat_answer(
        conversation_id=11, message_id=12, user_message_id=10, task_id=None,
        user_query="SQL Server isolation levels",
        answer="SQL Server isolation observations are unverified until reviewed.",
        created_at="2026-12-03T10:00:00Z",
    )
    router = create_router(require_client=lambda: None, token_provider=lambda: None)
    route = next(route for route in router.routes if route.path.endswith("/chat-candidate-context"))
    request = ChatCandidateContextRequest(version=1, topic="SQL Server", max_candidates=2, max_chars=2000)
    result = route.endpoint(request, x_contract_version="1", authorization=None)
    assert result["contract_version"] == 1
    assert result["trust"] == "unverified"
    assert result["items"][0]["status"] == "unverified"


def test_learning_api_rejects_wrong_contract_version():
    router = create_router(require_client=lambda: None, token_provider=lambda: None)
    route = next(route for route in router.routes if route.path.endswith("/chat-candidates"))
    with pytest.raises(HTTPException) as error:
        route.endpoint(_request(), x_contract_version="2", authorization=None)
    assert error.value.status_code == 426


def test_learning_api_enforces_optional_bearer_authentication():
    router = create_router(require_client=lambda: None, token_provider=lambda: "expected")
    route = next(route for route in router.routes if route.path.endswith("/chat-candidates"))
    with pytest.raises(HTTPException) as error:
        route.endpoint(_request(), x_contract_version="1", authorization="Bearer wrong")
    assert error.value.status_code == 401



def test_default_chat_candidate_router_is_owned_by_learning_module():
    from learning_module.api.candidates import router

    paths = {route.path for route in router.routes}
    assert "/api/learning/v1/chat-candidates" in paths
    assert "/api/learning/v1/chat-candidate-context" in paths
    assert "/api/learning/v1/retained-knowledge/{knowledge_id}" in paths
