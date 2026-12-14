from __future__ import annotations

import hashlib
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.learning.api.candidate_review_routes import create_candidate_review_router


def _connection_factory(path: Path):
    @contextmanager
    def connect():
        connection = sqlite3.connect(path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
    return connect


def _client(tmp_path: Path, *, task_result=None) -> TestClient:
    path = tmp_path / "candidate-review.sqlite3"
    content = "Candidate content whose exact hash must be checked before review."
    with sqlite3.connect(path) as connection:
        connection.execute(
            """CREATE TABLE temporary_knowledge_candidates (
                id INTEGER PRIMARY KEY, topic TEXT NOT NULL, content TEXT NOT NULL,
                content_sha256 TEXT NOT NULL, status TEXT NOT NULL, test_plan_json TEXT NOT NULL
            )"""
        )
        connection.execute(
            "INSERT INTO temporary_knowledge_candidates VALUES (1, ?, ?, ?, 'awaiting_test', '[]')",
            ("candidate topic", content, hashlib.sha256(content.encode()).hexdigest()),
        )
    sandbox = {
        "available": True, "consent_enabled": True,
        "runtime_configured": True, "execution_enabled": True,
    }
    channels = SimpleNamespace(list_candidate_channel_runs=lambda candidate_id: [])
    app = FastAPI()
    app.include_router(create_candidate_review_router(
        learning_connection=_connection_factory(path),
        require_client=lambda: None,
        sandbox_status=lambda: dict(sandbox),
        learning_candidate_channels=channels,
        enqueue_candidate_review=lambda *args, **kwargs: task_result or {"id": 101, "status": "queued"},
        enqueue_candidate_sandbox_review=lambda *args, **kwargs: task_result or {"id": 102, "status": "queued"},
    ))
    return TestClient(app)


def test_review_api_uses_injected_ports_and_preserves_candidate_hash_gate(tmp_path):
    client = _client(tmp_path)
    response = client.post(
        "/api/learning/candidates/1/review",
        json={"confirm": True, "request_id": "f47ac10b-58cc-4372-a567-0e02b2c3d479", "web_mode": "disabled"},
    )
    assert response.status_code == 202
    assert response.json()["task_id"] == 101
    assert response.json()["task_status"] == "queued"
    assert response.json()["candidate_id"] == 1


def test_sandbox_review_requires_explicit_confirmation_and_human_test_plan(tmp_path):
    client = _client(tmp_path)
    payload = {"confirm": False, "request_id": "f47ac10b-58cc-4372-a567-0e02b2c3d479"}
    assert client.post("/api/learning/candidates/1/sandbox-test", json=payload).status_code == 422
    payload["confirm"] = True
    response = client.post("/api/learning/candidates/1/sandbox-test", json=payload)
    assert response.status_code == 409
    assert "human-reviewed plan" in response.json()["detail"]


def test_candidate_review_api_has_no_host_or_cross_module_imports():
    import ast

    source = Path(__file__).parents[1] / "api" / "candidate_review_routes.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module)
    assert not [name for name in imported if name == "app" or name.startswith("app.")]


def test_review_api_returns_service_unavailable_when_task_runtime_cannot_queue(tmp_path):
    client = _client(tmp_path, task_result={"id": None, "status": "unavailable"})
    response = client.post(
        "/api/learning/candidates/1/review",
        json={"confirm": True, "request_id": "f47ac10b-58cc-4372-a567-0e02b2c3d479", "web_mode": "disabled"},
    )
    assert response.status_code == 503
    assert "was not queued" in response.json()["detail"]



def test_sandbox_review_degrades_when_sandbox_http_service_is_unavailable(tmp_path):
    path = tmp_path / "candidate-review.sqlite3"
    content = "Candidate content whose exact hash must be checked before review."
    with sqlite3.connect(path) as connection:
        connection.execute(
            """CREATE TABLE temporary_knowledge_candidates (
                id INTEGER PRIMARY KEY, topic TEXT NOT NULL, content TEXT NOT NULL,
                content_sha256 TEXT NOT NULL, status TEXT NOT NULL, test_plan_json TEXT NOT NULL
            )"""
        )
        connection.execute(
            "INSERT INTO temporary_knowledge_candidates VALUES (1, ?, ?, ?, 'awaiting_test', '[]')",
            ("candidate topic", content, hashlib.sha256(content.encode()).hexdigest()),
        )
    app = FastAPI()
    app.include_router(create_candidate_review_router(
        learning_connection=_connection_factory(path),
        require_client=lambda: None,
        sandbox_status=lambda: {
            "available": False, "consent_enabled": False,
            "runtime_configured": False, "execution_enabled": False,
        },
        learning_candidate_channels=SimpleNamespace(list_candidate_channel_runs=lambda _id: []),
        enqueue_candidate_review=lambda *_args, **_kwargs: {"id": 101, "status": "queued"},
        enqueue_candidate_sandbox_review=lambda *_args, **_kwargs: {"id": 102, "status": "queued"},
    ))
    response = TestClient(app).post(
        "/api/learning/candidates/1/sandbox-test",
        json={"confirm": True, "request_id": "f47ac10b-58cc-4372-a567-0e02b2c3d479"},
    )
    assert response.status_code == 409
    assert "unavailable" in response.json()["detail"]
