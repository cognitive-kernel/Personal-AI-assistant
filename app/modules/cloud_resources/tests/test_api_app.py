from __future__ import annotations

import importlib.metadata

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("fastapi.testclient")

from fastapi import FastAPI
from fastapi.testclient import TestClient

from cloud_resources.api.app import create_app
from cloud_resources.api.routes import create_cloud_resources_router
from cloud_resources.errors import (
    CloudResourceConflictError,
    CloudResourceError,
    CloudResourceNotFoundError,
)
from cloud_resources import application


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


def test_cloud_resources_api_is_composed_without_host_objects():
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


def test_standalone_api_app_exposes_health_and_versioned_task_contract():
    app = create_app()
    paths = set(app.openapi()["paths"])
    assert "/healthz" in paths
    assert "/api/cloud-resources/v1/tasks/execute" in paths


def test_standalone_cli_is_registered_and_binds_only_to_loopback(monkeypatch):
    entries = importlib.metadata.distribution("portable-cloud-resource-primitives").entry_points
    assert any(
        entry.group == "console_scripts" and entry.name == "cloud-resources-api"
        for entry in entries
    )

    import uvicorn
    captured = {}
    monkeypatch.setattr(
        uvicorn,
        "run",
        lambda application, **kwargs: captured.update({"app": application, **kwargs}),
    )
    monkeypatch.setenv("CLOUD_RESOURCES_PORT", "8016")

    from cloud_resources.api import app as app_module
    app_module.main()

    assert captured["host"] == "127.0.0.1"
    assert captured["port"] == 8016
    assert "/healthz" in captured["app"].openapi()["paths"]


def test_versioned_task_endpoint_uses_primitive_lease_identity(monkeypatch):
    captured = {}

    def fake_handler(payload, checkpoint, context):
        captured.update({
            "payload": payload,
            "checkpoint": checkpoint,
            "task_id": context.task_id,
            "worker_id": context.worker_id,
            "lease_epoch": context.lease_epoch,
        })
        return {"status": "completed", "count": 2}

    monkeypatch.setattr(application.discovery, "handle_discovery_task", fake_handler)
    router = create_cloud_resources_router(
        resource_service=FakeService(), planner=FakePlanner(),
        require_client=lambda: None, resource_error=CloudResourceError,
        not_found_error=CloudResourceNotFoundError,
        conflict_error=CloudResourceConflictError, planning_error=PlanningError,
    )
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    response = client.post(
        "/api/cloud-resources/v1/tasks/execute",
        json={
            "contract_version": 1,
            "task_type": "cloud.discover_resources",
            "task_id": 41,
            "worker_id": "worker-http",
            "lease_epoch": 9,
            "payload": {"trigger": "manual"},
            "checkpoint": {"phase": "before"},
        },
    )
    assert response.status_code == 200
    assert response.json() == {
        "contract_version": 1,
        "result": {"status": "completed", "count": 2},
    }
    assert captured == {
        "payload": {"trigger": "manual"},
        "checkpoint": {"phase": "before"},
        "task_id": 41,
        "worker_id": "worker-http",
        "lease_epoch": 9,
    }


def test_versioned_task_endpoint_rejects_unknown_task_type():
    router = create_cloud_resources_router(
        resource_service=FakeService(), planner=FakePlanner(),
        require_client=lambda: None, resource_error=CloudResourceError,
        not_found_error=CloudResourceNotFoundError,
        conflict_error=CloudResourceConflictError, planning_error=PlanningError,
    )
    app = FastAPI()
    app.include_router(router)
    response = TestClient(app).post(
        "/api/cloud-resources/v1/tasks/execute",
        json={
            "contract_version": 1,
            "task_type": "arbitrary.command",
            "task_id": 41,
            "worker_id": "worker-http",
            "lease_epoch": 9,
            "payload": {},
        },
    )
    assert response.status_code == 422
