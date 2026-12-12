import pytest

pytest.importorskip("fastapi")

from cloud_resources.api.routes import create_cloud_resources_router
from cloud_resources.errors import (
    CloudResourceError, CloudResourceNotFoundError, CloudResourceConflictError,
)


class PlanningError(ValueError):
    pass


class FakeService:
    def latest_discovery_run(self): return None
    def list_candidates(self, limit=100): return []
    def enqueue_discovery_task(self, *, manual): return {"id": 1}
    def list_resource_selection_plans(self, limit=20): return []
    def get_resource_selection_plan(self, plan_id): return {"plan_id": plan_id}
    def save_resource_selection_plan(self, plan): return plan
    def add_manual_candidate(self, **kwargs): return {"id": 1}
    def delete_candidate(self, candidate_id): return {"id": candidate_id}
    def review_candidate(self, candidate_id, **kwargs): return {"id": candidate_id}
    def review_claim(self, candidate_id, claim_id, **kwargs): return {"id": claim_id}


class FakePlanner:
    @staticmethod
    def build_selection_plan(candidates, requirements):
        return {"status": "no_eligible_candidate", "execution_authorized": False}


def test_cloud_resources_api_is_composed_from_module_ports():
    router = create_cloud_resources_router(
        resource_service=FakeService(), planner=FakePlanner(),
        require_client=lambda: None, resource_error=CloudResourceError,
        not_found_error=CloudResourceNotFoundError,
        conflict_error=CloudResourceConflictError, planning_error=PlanningError,
    )
    paths = {route.path for route in router.routes}
    assert paths == {
        "/api/cloud-resources", "/api/cloud-resources/discover",
        "/api/cloud-resources/plans", "/api/cloud-resources/plans/{plan_id}",
        "/api/cloud-resources/plan", "/api/cloud-resources/manual",
        "/api/cloud-resources/{candidate_id}",
        "/api/cloud-resources/{candidate_id}/review",
        "/api/cloud-resources/{candidate_id}/claims/{claim_id}/review",
        "/api/cloud-resources/v1/tasks/execute",
    }
    assert router.dependencies
