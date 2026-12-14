from __future__ import annotations

from chat.routes import router


def test_conversation_and_feedback_http_routes_are_module_owned():
    actual = {
        (route.path, tuple(sorted(route.methods or ())))
        for route in router.routes
    }
    assert ("/api/chat/v1/conversations", ("GET",)) in actual
    assert ("/api/chat/v1/conversations", ("POST",)) in actual
    assert ("/api/chat/v1/conversations/messages", ("POST",)) in actual
    assert ("/api/chat/v1/conversations/{conversation_id}", ("DELETE",)) in actual
    assert ("/api/chat/v1/conversations/{conversation_id}/messages", ("GET",)) in actual
    assert ("/api/chat/v1/conversations/{conversation_id}/messages", ("POST",)) in actual
    assert ("/api/chat/v1/conversations/{conversation_id}/messages/{message_id}/feedback", ("POST",)) in actual
    assert ("/api/conversations", ("GET",)) in actual
    assert ("/api/conversations", ("POST",)) in actual
    assert ("/api/conversations/{conversation_id}", ("DELETE",)) in actual
    assert (
        "/api/conversations/{conversation_id}/messages", ("GET",)
    ) in actual
    assert (
        "/api/conversations/{conversation_id}/messages", ("POST",)
    ) in actual
    assert (
        "/api/conversations/{conversation_id}/messages/{message_id}/feedback",
        ("POST",),
    ) in actual


def test_chat_contract_version_rejects_unknown_versions():
    import pytest
    from fastapi import HTTPException
    from chat.api.routes import _require_chat_contract_version

    _require_chat_contract_version("1")
    with pytest.raises(HTTPException) as error:
        _require_chat_contract_version("2")
    assert error.value.status_code == 426
