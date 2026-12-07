from app.modules.research import api


def test_research_public_api_exposes_chat_and_source_contracts_lazily():
    assert callable(api.discover_sources)
    assert callable(api.fetch_public_document)
    assert callable(api.create_source_router)
    assert callable(api.configure_chat_audit_http_transport)
    assert callable(api.chat.should_use_research)
    assert callable(api.chat.answer)
