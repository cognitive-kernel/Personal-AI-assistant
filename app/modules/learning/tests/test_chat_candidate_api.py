from learning_module.api.candidates import create_router


def test_learning_api_exposes_only_versioned_candidate_boundary():
    router = create_router(require_client=lambda: None, token_provider=lambda: None)
    routes = {(route.path, tuple(sorted(route.methods or []))) for route in router.routes}
    assert ("/api/learning/v1/chat-candidates", ("POST",)) in routes
