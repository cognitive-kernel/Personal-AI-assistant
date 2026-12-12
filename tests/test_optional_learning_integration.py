def test_chat_learning_integration_is_disabled_by_default(monkeypatch):
    from app.host.adapters.chat_history import _learning_enabled_from_environment
    monkeypatch.delenv("CHAT_LEARNING_API_ENABLED", raising=False)
    assert _learning_enabled_from_environment() is False
    monkeypatch.setenv("CHAT_LEARNING_API_ENABLED", "true")
    assert _learning_enabled_from_environment() is True
    monkeypatch.setenv("CHAT_LEARNING_API_ENABLED", "off")
    assert _learning_enabled_from_environment() is False


def test_programming_learning_integration_is_disabled_by_default(monkeypatch):
    from app.host.adapters.programming_tasks import _learning_enabled_from_environment
    monkeypatch.delenv("PROGRAMMING_LEARNING_API_ENABLED", raising=False)
    assert _learning_enabled_from_environment() is False
    monkeypatch.setenv("PROGRAMMING_LEARNING_API_ENABLED", "1")
    assert _learning_enabled_from_environment() is True
    monkeypatch.setenv("PROGRAMMING_LEARNING_API_ENABLED", "disabled")
    assert _learning_enabled_from_environment() is False
