from app.modules.autonomous_engineering.application import status_adapters


def test_ollama_status_uses_module_owned_metadata_and_probe_adapters(monkeypatch):
    captured = {}

    def fake_ollama_status(model, **ports):
        captured["model"] = model
        captured.update(ports)
        return {"online": True, "model": model}

    monkeypatch.setattr(status_adapters.ollama_status, "ollama_status", fake_ollama_status)
    context_variant = lambda value: value.endswith("-context")

    result = status_adapters.collect_ollama_status(
        "local-model",
        is_codex_context_variant=context_variant,
        allow_live_tool_probe=False,
    )

    assert result == {"online": True, "model": "local-model"}
    assert captured["model"] == "local-model"
    assert captured["is_context_variant"] is context_variant
    assert captured["allow_live_tool_probe"] is False
    assert callable(captured["build_opener"])
    assert captured["maximum_context_fn"] is status_adapters.ollama_metadata.maximum_context_tokens
    assert captured["supports_tool_calling_fn"] is status_adapters.ollama_metadata.supports_tool_calling
    assert callable(captured["recommended_context_details_fn"])
    assert callable(captured["tool_probe_fn"])
