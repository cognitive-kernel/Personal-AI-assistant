"""Deterministic in-process adapters for tests of versioned module HTTP clients."""
from __future__ import annotations

import socket
import threading
import time
from contextlib import contextmanager
from typing import Any

import httpx
import uvicorn
from app import main as host_main


def bridge_learning_knowledge(monkeypatch: Any, learning_module: Any) -> None:
    """Route Learning's HTTP client through the real Knowledge API handlers."""
    from app.modules.knowledge.api import factual_routes as knowledge_routes
    from app.modules.knowledge.api.factual_routes import (
        FactualKnowledgeRetrievalRequest,
        FactualReviewedClaimsPersistRequest,
    )

    # The handlers are composed on the public router, not exported as module
    # globals. Build the real router with inert ports for routes that these
    # focused tests do not invoke, then call its versioned persistence/retrieval
    # handlers directly.
    knowledge_router = knowledge_routes.create_factual_router(
        factual_source_checks=object(),
        factual_verification_tasks=object(),
        sandbox_consent=object(),
        sandbox_tasks=object(),
        task_manager=object(),
        active_claim_ids_provider=lambda: set(),
        get_settings=lambda: {},
        require_client=lambda: None,
    )

    def persist_reviewed_claims(**payload: Any) -> int:
        # Mirror Learning's real HTTP client: task ownership is one nested,
        # versioned contract field, never three optional top-level extras.
        task_context = payload.pop("task_context", None)
        expected_task_type = payload.pop("expected_task_type", None)
        expected_payload = payload.pop("expected_payload", None)
        if task_context is not None:
            task_id = getattr(task_context, "task_id", None)
            worker_id = getattr(task_context, "worker_id", None)
            lease_epoch = getattr(task_context, "lease_epoch", None)
            if (
                isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1
                or not isinstance(worker_id, str) or not worker_id.strip()
                or isinstance(lease_epoch, bool) or not isinstance(lease_epoch, int) or lease_epoch < 1
                or not isinstance(expected_task_type, str) or not expected_task_type.strip()
                or not isinstance(expected_payload, dict)
            ):
                return 0
            payload["task"] = {
                "task_id": task_id,
                "worker_id": worker_id,
                "lease_epoch": lease_epoch,
                "expected_task_type": expected_task_type,
                "expected_payload": expected_payload,
            }
        elif expected_task_type is not None or expected_payload is not None:
            return 0
        request = FactualReviewedClaimsPersistRequest(
            contract_version=1,
            **payload,
        )
        response = knowledge_router.persist_reviewed_factual_claims(request)
        return int(response["persisted_claim_count"])

    def retrieve_factual_knowledge(
        query: str,
        *,
        domain: str,
        environment_name: str,
        environment_version: str,
    ) -> list[dict[str, Any]]:
        request = FactualKnowledgeRetrievalRequest(
            contract_version=1,
            query=query,
            domain=domain,
            environment_name=environment_name,
            environment_version=environment_version,
        )
        response = knowledge_router.retrieve_verified_factual_knowledge(request)
        return list(response.get("items", []))

    monkeypatch.setattr(
        learning_module.knowledge_client,
        "persist_reviewed_claims",
        persist_reviewed_claims,
    )
    monkeypatch.setattr(
        learning_module.knowledge_client,
        "retrieve_factual_knowledge",
        retrieve_factual_knowledge,
    )


def bridge_learning_experience(monkeypatch: Any) -> None:
    """Route Learning warning writes through the real Experience v1 handler in-process.

    Worker unit tests use lightweight fake TaskContexts. Lease fencing itself is
    exercised against the real Task Runtime in test_experience_routes.py.
    """
    from app.modules.experience.api import routes as experience_routes
    from app.modules.experience.api.routes import FailureWarningRequest
    from app.modules.learning.infrastructure import experience_client

    def create_warning(**payload: Any) -> dict[str, Any]:
        payload.pop("task_contract", None)
        request = FailureWarningRequest(contract_version=1, task=None, **payload)
        return experience_routes.create_failure_warning(request)

    monkeypatch.setattr(experience_client, "record_failure_warning", create_warning)


@contextmanager
def live_host_app_client(monkeypatch: Any, app: Any):
    """Run the Host on loopback so module-owned HTTP workers exercise real routes."""
    # Clear worker lanes left by preceding TestClient-based tests before starting a real server.
    host_main.shutdown()
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = int(listener.getsockname()[1])
    origin = f"http://127.0.0.1:{port}"
    monkeypatch.setenv("TASK_RUNTIME_MODULES_BASE_URL", origin)
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", origin)
    # Module task handlers have their own API origin variable; set it explicitly
    # because earlier app startups may have populated it with a different test port.
    monkeypatch.setenv("LEARNING_API_BASE_URL", origin)
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            log_level="critical",
            access_log=False,
        )
    )
    thread = threading.Thread(target=server.run, name="test-host-http-server", daemon=True)
    thread.start()
    deadline = time.monotonic() + 30.0
    try:
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.02)
        if not server.started:
            raise RuntimeError("Test Host HTTP server did not finish startup.")
        with httpx.Client(base_url=origin, timeout=15.0) as client:
            yield client
    finally:
        server.should_exit = True
        thread.join(timeout=20.0)
        if thread.is_alive():
            raise RuntimeError("Test Host HTTP server did not shut down cleanly.")
