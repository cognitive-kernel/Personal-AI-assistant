from app.modules.research.application import chat


def test_research_chat_degrades_without_host_or_model_configuration(monkeypatch):
    monkeypatch.delenv("RESEARCH_OLLAMA_MODEL", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    assert chat.should_use_research("How do SQL query plans work?") is True
    assert chat.answer("Hello") == chat._generation_fallback("Hello")


def test_research_chat_uses_its_own_ollama_and_experience_clients(monkeypatch):
    calls = []
    monkeypatch.setattr(chat.ollama, "chat", lambda message, history=None, system_prompt=None: calls.append(message) or "direct reply")
    monkeypatch.setattr(chat.experience_capture_consent, "is_enabled", lambda: False)
    assert chat.answer("Hello") == "direct reply"
    assert calls == ["Hello"]


def test_research_factual_domain_mapping_is_local_and_conservative():
    assert chat.learning._factual_domain_for_topic("Python 3.12 documentation") == ("python", "3.12", "explicit_topic_version")
    assert chat.learning._factual_domain_for_topic("Python and SQL Server") is None


def test_research_direct_chat_degrades_on_unexpected_client_failure(monkeypatch):
    def fail(*_args, **_kwargs):
        raise RuntimeError("transport failure")
    monkeypatch.setattr(chat.ollama, "chat", fail)
    result = chat.answer("Hello")
    assert result == chat._generation_fallback("Hello")
