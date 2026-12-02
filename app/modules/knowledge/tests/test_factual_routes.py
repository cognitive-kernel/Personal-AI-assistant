from types import SimpleNamespace

from fastapi import FastAPI

from knowledge.api.factual_routes import create_factual_router


def test_factual_verification_router_uses_injected_host_ports():
    services = {
        "factual_source_checks": SimpleNamespace(),
        "factual_verification_tasks": SimpleNamespace(),
        "sandbox_consent": SimpleNamespace(),
        "sandbox_tasks": SimpleNamespace(),
        "task_manager": SimpleNamespace(),
        "active_claim_ids_provider": lambda: set(),
        "get_settings": lambda: {},
        "require_client": lambda: None,
    }
    router = create_factual_router(**services)
    app = FastAPI()
    app.include_router(router)
    paths = set(app.openapi()["paths"])
    assert "/api/factual-knowledge/test-history" in paths
    assert "/api/factual-knowledge/review-queue" in paths
    assert "/api/factual-knowledge/{knowledge_id}/approve-source" in paths
    assert "/api/factual-knowledge/{knowledge_id}/reject-source" in paths
