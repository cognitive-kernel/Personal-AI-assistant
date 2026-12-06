from types import SimpleNamespace

from app.modules.research.application import chat


def test_research_chat_imports_and_degrades_without_host_ports():
    chat.reset_ports()
    assert chat.should_use_research("How do SQL query plans work?") is True
    assert chat.answer("Hello") == chat._generation_fallback("Hello")


def test_research_chat_uses_explicit_runtime_ports_when_available():
    chat.reset_ports()
    calls = []
    chat.configure_ports(
        chat_audit=SimpleNamespace(record_research_run=lambda **kwargs: 1),
        experience=SimpleNamespace(
            search_relevant_experiences=lambda *_args, **_kwargs: [],
            search_relevant_failures=lambda *_args, **_kwargs: [],
        ),
        experience_capture_consent=SimpleNamespace(is_enabled=lambda: False),
        learning=SimpleNamespace(_factual_domain_for_topic=lambda _message: None),
        ollama=SimpleNamespace(chat=lambda message, history=None, system_prompt=None: calls.append(message) or "direct reply"),
    )
    assert chat.answer("Hello") == "direct reply"
    assert calls == ["Hello"]
    chat.reset_ports()
