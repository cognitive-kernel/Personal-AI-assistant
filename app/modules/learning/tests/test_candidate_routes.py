from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.learning.api.candidate_routes import create_candidate_router
from app.modules.learning.domain.claim_test_coverage import (
    evaluate_claim_test_coverage,
    extract_candidate_claims,
)
from app.modules.learning.domain.oracles import (
    ORACLE_CATALOG_VERSION,
    evaluate_candidate_claim,
    list_oracles,
)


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


def _client(tmp_path: Path) -> TestClient:
    path = tmp_path / "learning-candidates.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute(
            """CREATE TABLE temporary_knowledge_candidates (
                id INTEGER PRIMARY KEY, job_id INTEGER NOT NULL, topic TEXT NOT NULL,
                content TEXT NOT NULL, source_kind TEXT NOT NULL, source_urls_json TEXT NOT NULL,
                content_sha256 TEXT NOT NULL, quality_report_json TEXT NOT NULL,
                status TEXT NOT NULL, test_plan_json TEXT NOT NULL DEFAULT '[]',
                test_results_json TEXT NOT NULL DEFAULT '[]', failure_reason TEXT,
                promoted_knowledge_id INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        content = "A portable Learning candidate with an independently reviewable claim."
        connection.execute(
            """INSERT INTO temporary_knowledge_candidates(
                id, job_id, topic, content, source_kind, source_urls_json,
                content_sha256, quality_report_json, status
            ) VALUES (1, 1, 'candidate', ?, 'user_provided_text', ?, ?, ?, 'awaiting_test')""",
            (content, json.dumps(["https://docs.python.org/3/"]), hashlib.sha256(content.encode()).hexdigest(), json.dumps({"accepted": True})),
        )
    app = FastAPI()
    app.include_router(create_candidate_router(
        learning_connection=_connection_factory(path),
        require_client=lambda: None,
        oracle_catalog_version=ORACLE_CATALOG_VERSION,
        list_oracles=list_oracles,
        evaluate_candidate_claim=evaluate_candidate_claim,
        extract_candidate_claims=extract_candidate_claims,
        evaluate_claim_test_coverage=evaluate_claim_test_coverage,
    ))
    return TestClient(app)


def test_candidate_api_runs_with_only_explicit_ports(tmp_path):
    client = _client(tmp_path)
    listing = client.get("/api/learning/candidates")
    assert listing.status_code == 200
    assert listing.json()["count"] == 1
    detail = client.get("/api/learning/candidates/1")
    assert detail.status_code == 200
    assert detail.json()["candidate"]["integrity_valid"] is True
    assert client.get("/api/learning/candidates/oracles").json()["catalog_version"] == 1


def test_candidate_api_rejects_unconfirmed_plan_and_preserves_proposal_only_semantics(tmp_path):
    client = _client(tmp_path)
    payload = {
        "confirm": False,
        "oracle_reviewed": True,
        "review_note": "The expected result was checked against an independent reference.",
        "tests": [{
            "name": "behavior contract",
            "objective": "Check the stated behavior against a documented contract.",
            "expected_result": "The result must match the documented contract exactly.",
        }],
    }
    assert client.post("/api/learning/candidates/1/test-plan", json=payload).status_code == 422
    payload["confirm"] = True
    response = client.post("/api/learning/candidates/1/test-plan", json=payload)
    assert response.status_code == 201
    assert response.json()["executed"] is False
    assert response.json()["promoted"] is False


def test_learning_claim_coverage_is_owned_locally_without_cross_module_imports():
    content = "First statement is sufficiently long to be treated as a claim.\nSecond statement is also sufficiently long to be treated as a claim."
    claims = extract_candidate_claims(content, 9)
    assert [item["claim_id"] for item in claims] == ["9:1", "9:2"]
    result = evaluate_claim_test_coverage(
        [item["claim_id"] for item in claims],
        [{"test": "all claims", "claim_ids": [item["claim_id"] for item in claims]}],
    )
    assert result["complete"] is True


def test_candidate_api_implementation_has_no_host_or_other_module_imports():
    import ast

    source = Path(__file__).parents[1] / "api" / "candidate_routes.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module)
    assert not [name for name in imported if name == "app" or name.startswith("app.")]



def test_default_candidate_router_is_owned_by_learning_module():
    from learning_module.api.candidate_routes import router

    app = FastAPI()
    app.include_router(router)
    paths = set(app.openapi()["paths"])
    assert "/api/learning/v1/candidates" in paths
    assert "/api/learning/candidates" in paths
    assert "/api/learning/v1/candidates/{candidate_id}/test-plan" in paths
