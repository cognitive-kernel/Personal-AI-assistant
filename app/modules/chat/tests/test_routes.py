from __future__ import annotations

from chat.routes import router


def test_conversation_and_feedback_http_routes_are_module_owned():
    actual = {
        (route.path, tuple(sorted(route.methods or ())))
        for route in router.routes
    }
    assert ("/api/conversations", ("GET",)) in actual
    assert ("/api/conversations", ("POST",)) in actual
    assert ("/api/conversations/{conversation_id}", ("DELETE",)) in actual
    assert (
        "/api/conversations/{conversation_id}/messages", ("GET",)
    ) in actual
    assert (
        "/api/conversations/{conversation_id}/messages/{message_id}/feedback",
        ("POST",),
    ) in actual
