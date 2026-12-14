from app.modules.research import api


def test_research_public_api_exposes_module_owned_clients_and_routes_lazily():
    assert callable(api.discover_sources)
    assert callable(api.fetch_public_document)
    assert callable(api.create_source_router)
    assert callable(api.create_router)
    assert callable(api.handle_research_task)
    assert api.TaskRuntimeUnavailable.__module__.endswith("task_runtime_client")
    assert api.ChatUnavailable.__module__.endswith("chat_client")
    assert callable(api.chat.should_use_research)
    assert callable(api.chat.answer)
