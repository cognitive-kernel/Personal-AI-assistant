import pytest


fastapi = pytest.importorskip("fastapi")

from app.modules.self_improvement.api.routes import create_self_improvement_router


class FakeService:
    def list_proposals(self, limit): return []
    def create_proposal(self, title, rationale, patch): return {"id": 1}
    def get_proposal(self, proposal_id): return {"id": proposal_id}
    def proposal_events(self, proposal_id): return []
    def validate_proposal(self, proposal_id): return {"id": proposal_id}
    def static_check_proposal(self, proposal_id, *, confirm): return {"id": proposal_id}
    def approve_for_pr(self, proposal_id, *, confirm): return {"id": proposal_id}
    def open_review_pull_request(self, proposal_id, *, confirm): return {"url": "https://example.test/pr/1"}
    def open_rollback_pull_request(self, proposal_id, *, confirm): return {"url": "https://example.test/pr/2"}
    def reject_proposal(self, proposal_id, *, confirm, reason=""): return {"id": proposal_id}


class DomainError(ValueError):
    pass


def test_route_factory_is_host_independent_and_registers_all_proposal_actions():
    router = create_self_improvement_router(
        service=FakeService(),
        require_client=lambda: None,
        proposal_error=DomainError,
    )
    paths = {route.path for route in router.routes}
    assert paths == {
        "/api/self-improvement/proposals",
        "/api/self-improvement/proposals/{proposal_id}",
        "/api/self-improvement/proposals/{proposal_id}/events",
        "/api/self-improvement/proposals/{proposal_id}/validate",
        "/api/self-improvement/proposals/{proposal_id}/static-check",
        "/api/self-improvement/proposals/{proposal_id}/approve",
        "/api/self-improvement/proposals/{proposal_id}/open-pr",
        "/api/self-improvement/proposals/{proposal_id}/rollback-pr",
        "/api/self-improvement/proposals/{proposal_id}/reject",
    }
    assert router.dependencies
