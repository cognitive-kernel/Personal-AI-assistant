
from app.modules.task_runtime.database import connection as task_runtime_connection
import hashlib
import json
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from app import db, experience, learning, learning_durable_budget, learning_review_channels as review, task_manager
from app.learning_review_tasks import handle_candidate_review
from app.main import app
from app.task_worker import TaskContext


@pytest.fixture
def review_store(tmp_path, monkeypatch):
    from tests.module_http_adapters import bridge_learning_experience
    bridge_learning_experience(monkeypatch)
    # Task Runtime remains disabled by default; tests that need dispatch install
    # an HTTP-opener fake at the module-owned client boundary. No Host transport is injected.
    monkeypatch.delenv("TASK_RUNTIME_API_BASE_URL", raising=False)
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "legacy-learning.db"))
    monkeypatch.setenv("LEARNING_MODULE_DB_PATH", str(tmp_path / "learning-module.db"))
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "task-runtime.db"))
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.db"))
    monkeypatch.setenv("SANDBOX_DB_PATH", str(tmp_path / "sandbox.db"))
    db.init_databases()
    from app.modules.learning.infrastructure import database as learning_database
    from app.modules.learning.infrastructure.migrations import initialize_learning_store
    initialize_learning_store()
    monkeypatch.setattr(db, "learning_connection", learning_database.connection)
    return TestClient(app, client=("127.0.0.1", 12345))



def _mock_task_runtime_http(monkeypatch):
    from app.modules.learning.infrastructure import task_runtime_client

    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "http://127.0.0.1:8000")

    class Response:
        def __init__(self, value):
            self.raw = json.dumps(value).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit=-1):
            return self.raw

    class Opener:
        def open(self, request, timeout):
            assert request.full_url == "http://127.0.0.1:8000/api/tasks/v1/managed"
            assert request.get_header("X-contract-version") == "1"
            body = json.loads(request.data.decode("utf-8"))
            task = task_manager.create_task(
                body["task_type"],
                body["payload"],
                priority=body["priority"],
                max_attempts=body["max_attempts"],
                dedupe_key=body["dedupe_key"],
            )
            return Response(task)

    monkeypatch.setattr(task_runtime_client, "build_opener", lambda *_args: Opener())


def _candidate(*, topic="Python candidate review", content="A temporary lesson with a specific testable claim."):
    job = learning.create_job(topic, source_text="Original user source with enough text for a stored evidence context.")
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    with db.learning_connection() as connection:
        cursor = connection.execute(
            """INSERT INTO temporary_knowledge_candidates(
                   job_id, topic, content, source_kind, source_urls_json,
                   content_sha256, quality_report_json
               ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (job["id"], topic, content, "user_provided_text",
             json.dumps(["https://docs.python.org/3/"]), digest, json.dumps({"accepted": True})),
        )
        return int(cursor.lastrowid), job["id"]


def _test_plan_hash(candidate_id: int) -> str:
    with db.learning_connection() as connection:
        raw = connection.execute(
            "SELECT test_plan_json FROM temporary_knowledge_candidates WHERE id=?", (candidate_id,)
        ).fetchone()["test_plan_json"]
    plan = json.loads(raw)
    canonical = json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def test_web_research_persists_context_without_promoting_candidate(review_store, monkeypatch):
    from app.modules.learning.infrastructure import research_client as web_sources
    candidate_id, _job_id = _candidate()
    monkeypatch.setattr(
        web_sources,
        "discover_sources",
        lambda query, limit: [
            web_sources.SourceDocument(
                url="https://docs.python.org/3/library/stdtypes.html",
                title="Python built-in types",
                text="A bounded source excerpt that gives context for the candidate lesson and its conditions.",
            )
        ],
    )

    monkeypatch.setattr(
        review, "review_answer_claims",
        lambda question, answer, sources, *, model_override=None: {
            "passed": False, "overall": "insufficient_evidence", "claims": [],
            "error": "test_review_unavailable",
        },
    )
    result = review.research_candidate_online(candidate_id, "Python built-in types", limit=1)

    assert result["status"] == "completed"
    assert result["claim_review"]["error"] == "test_review_unavailable"
    assert result["stored"] == 1
    with db.learning_connection() as connection:
        candidate = connection.execute(
            "SELECT status, trust_level, learning_status FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
        evidence = connection.execute(
            "SELECT evidence_kind, source_url, source_sha256 FROM knowledge_review_evidence WHERE candidate_id=?",
            (candidate_id,),
        ).fetchone()
    assert tuple(candidate) == ("awaiting_test", "L0", "unverified")
    assert evidence["evidence_kind"] == "context"
    assert evidence["source_url"].startswith("https://")
    assert len(evidence["source_sha256"]) == 64


def test_stale_review_worker_cannot_persist_web_or_peer_artifacts(review_store, monkeypatch):
    from app.modules.learning.infrastructure import research_client as web_sources
    from app.learning_review_tasks import LEARNING_REVIEW_TASK_TYPE

    task_manager.initialize_task_store()
    candidate_id, job_id = _candidate()
    payload = {
        "candidate_id": candidate_id,
        "query": "Python built-in types",
        "web_mode": "search",
    }

    def claimed_context(worker_id):
        task = task_manager.create_task(
            LEARNING_REVIEW_TASK_TYPE, payload, max_attempts=3
        )
        claimed = task_manager.claim_next_task(worker_id)
        assert claimed is not None and claimed["id"] == task["id"]
        return task, TaskContext(
            task_id=task["id"],
            worker_id=worker_id,
            lease_epoch=claimed["lease_epoch"],
        )

    def reclaim(context):
        with task_runtime_connection() as connection:
            connection.execute(
                "UPDATE task_queue SET lease_expires_at=? WHERE id=?",
                ("2000-01-01T00:00:00.000000+00:00", context.task_id),
            )
        reclaimed = task_manager.claim_next_task(context.worker_id)
        assert reclaimed is not None and reclaimed["id"] == context.task_id
        assert reclaimed["lease_epoch"] > context.lease_epoch

    budget_task, budget_context = claimed_context("stale-review-budget")
    reclaim(budget_context)
    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        learning_durable_budget.reserve_job_budget(
            job_id, "candidate_review_web_stale",
            calls=1, predict_tokens=1800,
            task_context=budget_context,
            expected_task_type=LEARNING_REVIEW_TASK_TYPE,
            expected_payload=payload,
        )
    with db.learning_connection() as connection:
        budget_rows = connection.execute(
            "SELECT COUNT(*) FROM learning_pipeline_budgets WHERE job_id=?",
            (job_id,),
        ).fetchone()[0]
        reservation_rows = connection.execute(
            "SELECT COUNT(*) FROM learning_pipeline_budget_reservations WHERE job_id=?",
            (job_id,),
        ).fetchone()[0]
    assert budget_rows == 0
    assert reservation_rows == 0
    assert task_manager.get_task(budget_task["id"])["lease_epoch"] > budget_context.lease_epoch

    web_task, web_context = claimed_context("stale-web-review")
    monkeypatch.setattr(
        web_sources,
        "discover_sources",
        lambda _query, limit: (
            reclaim(web_context)
            or [web_sources.SourceDocument(
                url="https://docs.python.org/3/library/stdtypes.html",
                title="Python built-in types",
                text="A source excerpt returned after the original review lease was reclaimed.",
            )]
        ),
    )
    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        review.research_candidate_online(
            candidate_id, payload["query"], limit=1,
            task_context=web_context,
            expected_task_type=LEARNING_REVIEW_TASK_TYPE,
            expected_payload=payload,
        )

    peer_task, peer_context = claimed_context("stale-peer-review")
    monkeypatch.setenv(
        "PEER_AI_PROVIDERS_JSON",
        json.dumps([{
            "provider": "test-peer",
            "base_url": "https://peer.example.test",
            "model": "review-model",
        }]),
    )
    monkeypatch.setattr(
        review,
        "_validate_peer_endpoint",
        lambda _url: ("https", "peer.example.test", "93.184.216.34"),
    )

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self, _limit):
            answer = json.dumps({
                "stance": "mixed", "claims": [], "citations": [],
                "limitations": [], "applications": [], "testable_tests": [],
            })
            return json.dumps({
                "usage": {"prompt_tokens": 10, "completion_tokens": 10},
                "choices": [{"message": {"content": answer}}],
            }).encode("utf-8")

    class FakeOpener:
        def open(self, _request, timeout):
            reclaim(peer_context)
            return FakeResponse()

    monkeypatch.setattr(review, "_build_peer_opener", lambda *_handlers: FakeOpener())
    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        review.consult_configured_peer_ais(
            candidate_id, limit=1,
            task_context=peer_context,
            expected_task_type=LEARNING_REVIEW_TASK_TYPE,
            expected_payload=payload,
        )

    with db.learning_connection() as connection:
        evidence_count = connection.execute(
            "SELECT COUNT(*) FROM knowledge_review_evidence WHERE candidate_id=?",
            (candidate_id,),
        ).fetchone()[0]
        attempt_count = connection.execute(
            "SELECT COUNT(*) FROM knowledge_review_attempts WHERE candidate_id=?",
            (candidate_id,),
        ).fetchone()[0]
        peer_count = connection.execute(
            "SELECT COUNT(*) FROM knowledge_peer_consultations WHERE candidate_id=?",
            (candidate_id,),
        ).fetchone()[0]
    assert evidence_count == 0
    assert attempt_count == 0
    assert peer_count == 0
    assert task_manager.get_task(web_task["id"])["lease_epoch"] > web_context.lease_epoch
    assert task_manager.get_task(peer_task["id"])["lease_epoch"] > peer_context.lease_epoch


def test_missing_peer_configuration_is_recorded_without_failure_or_promotion(review_store, monkeypatch):
    candidate_id, _job_id = _candidate()
    monkeypatch.delenv("PEER_AI_PROVIDERS_JSON", raising=False)

    result = review.consult_configured_peer_ais(candidate_id)

    assert result["status"] == "unconfigured"
    assert result["consulted"] == 0
    with db.learning_connection() as connection:
        attempt = connection.execute(
            "SELECT channel, status FROM knowledge_review_attempts WHERE candidate_id=? ORDER BY id DESC LIMIT 1",
            (candidate_id,),
        ).fetchone()
        candidate = connection.execute(
            "SELECT trust_level, learning_status, status FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
    assert tuple(attempt) == ("peer_ai", "unconfigured")
    assert tuple(candidate) == ("L0", "unverified", "awaiting_test")


def test_configured_peer_response_is_audited_but_not_treated_as_truth(review_store, monkeypatch):
    candidate_id, _job_id = _candidate()
    monkeypatch.setenv("PEER_AI_PROVIDERS_JSON", json.dumps([{
        "provider": "local-test-provider",
        "base_url": "http://127.0.0.1:8000/v1",
        "model": "review-model-a",
    }]))
    answer = json.dumps({
        "stance": "supports",
        "claims": [{"claim": "Example claim", "confidence": 0.7}],
        "citations": [],
        "limitations": ["This is model opinion only."],
        "applications": [],
        "testable_tests": [],
    })
    body = json.dumps({
        "choices": [{"message": {"content": answer}}],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 500, "total_tokens": 1500},
    }).encode("utf-8")

    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, size): return body

    captured = {}
    class FakeOpener:
        def open(self, request, timeout):
            captured["url"] = request.full_url
            captured["timeout"] = timeout
            return Response()

    def fake_build_opener(*handlers):
        captured["handlers"] = handlers
        return FakeOpener()

    monkeypatch.setattr(review, "_build_peer_opener", fake_build_opener)
    monkeypatch.setattr(
        review, "get_settings",
        lambda: {"learning_model_pricing_json": json.dumps({
            "review-model-a": {
                "input_usd_per_million_tokens": "0.10",
                "output_usd_per_million_tokens": "0.20",
                "pricing_version": "test-pricing-v1",
            }
        })},
    )
    result = review.consult_configured_peer_ais(candidate_id)

    assert result["status"] == "completed"
    assert result["consulted"] == 1
    assert result["provider_usage"]["local-test-provider"]["prompt_tokens"] == 1000
    assert result["provider_usage"]["local-test-provider"]["completion_tokens"] == 500
    assert result["provider_cost_estimates"]["local-test-provider"]["total_usd"] == "0.00020000"
    assert result["provider_cost_estimates"]["local-test-provider"]["is_invoice"] is False
    assert captured["url"] == "http://127.0.0.1:8000/v1/chat/completions"
    assert captured["timeout"] == 15
    with db.learning_connection() as connection:
        peer = connection.execute(
            """SELECT provider, model_name, prompt_version, stance, response_sha256
               FROM knowledge_peer_consultations WHERE candidate_id=?""",
            (candidate_id,),
        ).fetchone()
        attempt = connection.execute(
            """SELECT details_json FROM knowledge_review_attempts
               WHERE candidate_id=? AND channel='peer_ai' ORDER BY id DESC LIMIT 1""",
            (candidate_id,),
        ).fetchone()
        candidate = connection.execute(
            "SELECT trust_level, learning_status, status FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
    assert peer["provider"] == "local-test-provider"
    assert peer["model_name"] == "review-model-a"
    assert peer["prompt_version"] == review.PEER_REVIEW_PROMPT_VERSION
    assert peer["stance"] == "supports"
    assert len(peer["response_sha256"]) == 64
    assert json.loads(attempt["details_json"])["provider_usage"]["local-test-provider"]["usage_available"] is True
    assert json.loads(attempt["details_json"])["provider_cost_estimates"]["local-test-provider"]["pricing_version"] == "test-pricing-v1"
    assert tuple(candidate) == ("L0", "unverified", "awaiting_test")


def test_peer_provider_rejects_plain_http_non_loopback(review_store, monkeypatch):
    candidate_id, _job_id = _candidate()
    monkeypatch.setenv("PEER_AI_PROVIDERS_JSON", json.dumps([{
        "provider": "unsafe-provider",
        "base_url": "http://example.com/v1",
        "model": "review-model",
    }]))
    monkeypatch.setattr(
        review.urllib.request, "urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("network call must not happen")),
    )

    result = review.consult_configured_peer_ais(candidate_id)

    assert result["status"] == "unavailable"
    assert result["consulted"] == 0
    assert result["errors"][0]["error"] == "endpoint_must_be_https_or_loopback_without_credentials"


def test_candidate_review_queue_is_idempotent_and_hash_gated(review_store, monkeypatch):
    _mock_task_runtime_http(monkeypatch)
    candidate_id, _job_id = _candidate()
    request = {
        "confirm": True,
        "request_id": "d25e9f80-7c5e-4ed0-9a55-4f12718b5f89",
        "query": "Python candidate review",
        "web_mode": "disabled",
    }
    first = review_store.post(f"/api/learning/candidates/{candidate_id}/review", json=request)
    second = review_store.post(f"/api/learning/candidates/{candidate_id}/review", json=request)
    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["task_id"] == second.json()["task_id"]
    task = task_manager.get_task(first.json()["task_id"])
    assert task["task_type"] == "learning.review_candidate"
    assert task["payload"] == {
        "candidate_id": candidate_id,
        "query": "Python candidate review",
        "web_mode": "disabled",
    }

    with db.learning_connection() as connection:
        connection.execute(
            "UPDATE temporary_knowledge_candidates SET content='tampered' WHERE id=?",
            (candidate_id,),
        )
    blocked = review_store.post(
        f"/api/learning/candidates/{candidate_id}/review",
        json={**request, "request_id": "8f9dba44-2a10-4b20-bbcb-7a0fbe2fda15"},
    )
    assert blocked.status_code == 409


def test_candidate_review_history_returns_audit_and_never_claims_promotion(review_store):
    candidate_id, _job_id = _candidate()
    review.record_review_attempt(
        candidate_id, channel="web_research", status="unconfigured",
        details={"reason": "test"},
    )
    review.record_review_evidence(
        candidate_id,
        evidence_kind="context",
        source_url="https://docs.python.org/3/",
        source_title="Python docs",
        excerpt="A source excerpt used for context; support has not been independently adjudicated.",
        reliability_note="Fetched for review only.",
    )

    response = review_store.get(f"/api/learning/candidates/{candidate_id}/review-history")

    assert response.status_code == 200
    result = response.json()
    assert result["promoted"] is False
    assert result["attempts"][0]["channel"] == "web_research"
    assert result["evidence"][0]["evidence_kind"] == "context"
    with db.learning_connection() as connection:
        candidate = connection.execute(
            "SELECT trust_level, learning_status, status FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
    assert tuple(candidate) == ("L0", "unverified", "awaiting_test")


def test_candidate_review_worker_runs_channels_independently_and_never_promotes(review_store, monkeypatch):
    candidate_id, job_id = _candidate()
    checkpoints = []
    class Context:
        task_id = 101
        worker_id = "test-worker"
        lease_epoch = 1
        def checkpoint(self, value): checkpoints.append(value)
        def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
            return None
        @contextmanager
        def mutation_guard(self, *, expected_task_type, expected_payload):
            yield lambda: None

    monkeypatch.setattr(review, "research_candidate_online", lambda *args, **kwargs: {"status": "unavailable"})
    monkeypatch.setattr(review, "consult_configured_peer_ais", lambda *args, **kwargs: {"status": "unconfigured"})
    result = handle_candidate_review(
        {"candidate_id": candidate_id, "query": "Python candidate review", "web_mode": "search"},
        None,
        Context(),
    )

    assert result["channels"]["web_research"]["status"] == "unavailable"
    assert result["channels"]["peer_ai"]["status"] == "unconfigured"
    assert result["promoted"] is False
    assert [item["phase"] for item in checkpoints] == [
        "candidate_review_started", "candidate_review_peer_ai", "candidate_review_completed"
    ]
    from app import learning_candidate_channels
    channel_runs = learning_candidate_channels.list_candidate_channel_runs(candidate_id)
    assert {item["channel"]: item["status"] for item in channel_runs} == {
        "research_web": "skipped", "peer_ai": "skipped"
    }
    with db.learning_connection() as connection:
        candidate = connection.execute(
            "SELECT trust_level, learning_status, status FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
    assert tuple(candidate) == ("L0", "unverified", "awaiting_test")

    from app.learning_durable_budget import get_job_budget
    first_budget = get_job_budget(job_id)
    assert first_budget["calls_used"] == 4
    assert first_budget["predict_tokens_reserved"] == 6300
    repeated = handle_candidate_review(
        {"candidate_id": candidate_id, "query": "Python candidate review", "web_mode": "search"},
        None,
        Context(),
    )
    assert repeated["channels"] == result["channels"]
    assert get_job_budget(job_id)["calls_used"] == first_budget["calls_used"]
    assert get_job_budget(job_id)["predict_tokens_reserved"] == first_budget["predict_tokens_reserved"]


def test_shared_pipeline_budget_blocks_review_actions_when_job_budget_is_exhausted(review_store, monkeypatch):
    from app.learning_durable_budget import reserve_job_budget
    candidate_id, job_id = _candidate()
    reserve_job_budget(job_id, "preexisting_budget_usage", calls=7, predict_tokens=1)
    called = []
    monkeypatch.setattr(review, "research_candidate_online", lambda *args, **kwargs: called.append("web") or {"status": "completed"})
    monkeypatch.setattr(review, "consult_configured_peer_ais", lambda *args, **kwargs: called.append("peer") or {"status": "completed"})

    class Context:
        task_id = 808
        worker_id = "test-worker"
        lease_epoch = 1
        def checkpoint(self, value): pass
        def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
            return None
        @contextmanager
        def mutation_guard(self, *, expected_task_type, expected_payload):
            yield lambda: None

    result = handle_candidate_review(
        {"candidate_id": candidate_id, "query": "Python candidate review", "web_mode": "search"},
        None,
        Context(),
    )

    assert result["channels"]["web_research"]["reason"] == "shared_pipeline_budget_exhausted"
    assert result["channels"]["peer_ai"]["reason"] == "shared_pipeline_budget_exhausted"
    assert called == []
    from app.learning_durable_budget import get_job_budget
    assert get_job_budget(job_id)["calls_used"] == 7


def test_candidate_sandbox_review_requires_consent_configuration_and_reviewed_plan(review_store, monkeypatch, tmp_path):
    _mock_task_runtime_http(monkeypatch)
    candidate_id, _job_id = _candidate(content="A candidate example.\n\n```python\nprint('safe example')\n```")
    request = {"confirm": True, "request_id": "8a1f3e2a-1f3d-4b7e-9d11-2d2e2fba7c88"}
    path = f"/api/learning/candidates/{candidate_id}/sandbox-test"

    denied = review_store.post(path, json=request)
    assert denied.status_code == 409

    with db.learning_connection() as connection:
        connection.execute(
            "UPDATE temporary_knowledge_candidates SET test_plan_json=? WHERE id=?",
            (json.dumps({"version": 2, "oracle_reviewed": True, "tests": [{"name": "reviewed", "python_test_code": "print('safe example')", "expected_stdout": "ok"}]}), candidate_id),
        )
    docker = tmp_path / "docker"
    docker.write_text("test executable", encoding="utf-8")
    monkeypatch.setenv("SANDBOX_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_DOCKER_EXECUTABLE", str(docker))
    monkeypatch.setenv("SANDBOX_PYTHON_IMAGE", "python:3.12-slim@sha256:" + "a" * 64)
    from app.modules.learning.api import sandbox_client as api_sandbox_client
    monkeypatch.setattr(api_sandbox_client, "execution_status", lambda: {
        "available": True, "consent_enabled": True,
        "runtime_configured": True, "execution_enabled": True,
    })

    queued = review_store.post(path, json=request)
    assert queued.status_code == 202, queued.text
    task = task_manager.get_task(queued.json()["task_id"])
    assert task["task_type"] == "learning.sandbox_candidate"
    assert task["payload"]["content_sha256"] == hashlib.sha256(
        "A candidate example.\n\n```python\nprint('safe example')\n```".encode()
    ).hexdigest()
    assert task["payload"]["test_plan_sha256"] == _test_plan_hash(candidate_id)
    duplicate = review_store.post(path, json=request)
    assert duplicate.status_code == 202
    assert duplicate.json()["task_id"] == queued.json()["task_id"]

    from app.learning_review_tasks import handle_candidate_sandbox_review
    from app.learning_review_tasks import PermanentCandidateReviewError
    with db.learning_connection() as connection:
        connection.execute(
            "UPDATE temporary_knowledge_candidates SET test_plan_json=? WHERE id=?",
            (json.dumps({"version": 2, "oracle_reviewed": True, "tests": [{
                "name": "tampered", "python_test_code": "print('changed')", "expected_stdout": "changed",
            }]}), candidate_id),
        )
    class Context:
        task_id = 205
        worker_id = "test-worker"
        lease_epoch = 1
        def checkpoint(self, value): pass
        def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
            return None
        @contextmanager
        def mutation_guard(self, *, expected_task_type, expected_payload):
            yield lambda: None
        def control_status(self): return "running"
    with pytest.raises(PermanentCandidateReviewError, match="test plan changed"):
        handle_candidate_sandbox_review(task["payload"], None, Context())


def test_candidate_sandbox_worker_runs_reviewed_test_code_and_never_promotes(review_store, monkeypatch, tmp_path):
    from app.learning_review_tasks import handle_candidate_sandbox_review
    from app.modules.learning.infrastructure import sandbox_client

    content = "Example lesson.\n\n```python\nprint('safe example')\n```"
    candidate_id, _job_id = _candidate(content=content)
    digest = hashlib.sha256(content.encode()).hexdigest()
    with db.learning_connection() as connection:
        connection.execute(
            "UPDATE temporary_knowledge_candidates SET test_plan_json=? WHERE id=?",
            (json.dumps({"version": 2, "oracle_reviewed": True, "tests": [{"name": "reviewed", "python_test_code": "print('safe example')", "expected_stdout": "ok"}]}), candidate_id),
        )
    docker = tmp_path / "docker"
    docker.write_text("test executable", encoding="utf-8")
    monkeypatch.setenv("SANDBOX_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_DOCKER_EXECUTABLE", str(docker))
    monkeypatch.setenv("SANDBOX_PYTHON_IMAGE", "python:3.12-slim@sha256:" + "a" * 64)
    monkeypatch.setattr(sandbox_client, "execution_status", lambda: {
        "available": True, "consent_enabled": True,
        "runtime_configured": True, "execution_enabled": True,
    })
    calls = []
    monkeypatch.setattr(
        sandbox_client, "execute_test",
        lambda source, **kwargs: (calls.append(source) or {
            "execution_status": "succeeded", "exit_code": 0,
            "stdout": "ok", "stderr": "", "duration_ms": 1, "reason": None,
        }),
    )

    class Context:
        task_id = 202
        worker_id = "test-worker"
        lease_epoch = 1
        def checkpoint(self, value): pass
        def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
            return None
        @contextmanager
        def mutation_guard(self, *, expected_task_type, expected_payload):
            yield lambda: None
        def control_status(self): return "running"

    result = handle_candidate_sandbox_review(
        {"candidate_id": candidate_id, "content_sha256": digest, "test_plan_sha256": _test_plan_hash(candidate_id), "request_id": "sandbox-request"},
        None,
        Context(),
    )

    assert calls == ["print('safe example')"]
    assert result["status"] == "completed"
    assert result["promoted"] is False
    with db.learning_connection() as connection:
        candidate = connection.execute(
            "SELECT status, trust_level, learning_status FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
        attempt = connection.execute(
            "SELECT channel, status, details_json FROM knowledge_review_attempts WHERE candidate_id=? ORDER BY id DESC LIMIT 1",
            (candidate_id,),
        ).fetchone()
        ledger_run = connection.execute(
            "SELECT channel, status FROM learning_candidate_channel_runs WHERE candidate_id=? AND channel='sandbox'",
            (candidate_id,),
        ).fetchone()
    assert tuple(candidate) == ("awaiting_test", "L0", "unverified")
    assert tuple(attempt[:2]) == ("sandbox", "completed")
    assert tuple(ledger_run) == ("sandbox", "succeeded")
    assert json.loads(attempt["details_json"])["interpretation"].startswith("Human-attested expected stdout")


def test_candidate_sandbox_records_missing_docker_as_unavailable_not_failed(review_store, monkeypatch, tmp_path):
    from app.learning_review_tasks import handle_candidate_sandbox_review
    from app.modules.learning.infrastructure import sandbox_client

    content = "Example lesson.\n\n```python\nprint('safe example')\n```"
    candidate_id, _job_id = _candidate(content=content)
    digest = hashlib.sha256(content.encode()).hexdigest()
    with db.learning_connection() as connection:
        connection.execute(
            "UPDATE temporary_knowledge_candidates SET test_plan_json=? WHERE id=?",
            (json.dumps({"version": 2, "oracle_reviewed": True, "tests": [{"name": "reviewed", "python_test_code": "print('safe example')", "expected_stdout": "ok"}]}), candidate_id),
        )
    docker = tmp_path / "docker"
    docker.write_text("test executable", encoding="utf-8")
    monkeypatch.setenv("SANDBOX_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_DOCKER_EXECUTABLE", str(docker))
    monkeypatch.setenv("SANDBOX_PYTHON_IMAGE", "python:3.12-slim@sha256:" + "a" * 64)
    monkeypatch.setattr(sandbox_client, "execution_status", lambda: {
        "available": True, "consent_enabled": True,
        "runtime_configured": True, "execution_enabled": True,
    })
    monkeypatch.setattr(sandbox_client, "execute_test", lambda *args, **kwargs: {
        "execution_status": "unavailable", "exit_code": None,
        "stdout": "", "stderr": "", "duration_ms": 1, "reason": "sandbox service unavailable",
    })

    class Context:
        task_id = 203
        worker_id = "test-worker"
        lease_epoch = 1
        def checkpoint(self, value): pass
        def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
            return None
        @contextmanager
        def mutation_guard(self, *, expected_task_type, expected_payload):
            yield lambda: None
        def control_status(self): return "running"

    result = handle_candidate_sandbox_review(
        {"candidate_id": candidate_id, "content_sha256": digest, "test_plan_sha256": _test_plan_hash(candidate_id), "request_id": "sandbox-unavailable"},
        None, Context(),
    )
    assert result["status"] == "unavailable"
    assert result["executed"] == 0
    with db.learning_connection() as connection:
        attempt = connection.execute(
            "SELECT status FROM knowledge_review_attempts WHERE candidate_id=? ORDER BY id DESC LIMIT 1",
            (candidate_id,),
        ).fetchone()
    assert attempt["status"] == "unavailable"


def test_cancelled_sandbox_run_does_not_create_test_failure_experience(review_store, monkeypatch, tmp_path):
    from app.learning_review_tasks import handle_candidate_sandbox_review
    from app.modules.learning.infrastructure import sandbox_client

    content = "Lesson stopped by user."
    candidate_id, _job_id = _candidate(content=content)
    digest = hashlib.sha256(content.encode()).hexdigest()
    with db.learning_connection() as connection:
        connection.execute(
            "UPDATE temporary_knowledge_candidates SET test_plan_json=? WHERE id=?",
            (json.dumps({"version": 2, "oracle_reviewed": True, "tests": [{
                "name": "cancelled", "python_test_code": "print('not-run')", "expected_stdout": "not-run",
            }]}), candidate_id),
        )
    docker = tmp_path / "docker"
    docker.write_text("test executable", encoding="utf-8")
    monkeypatch.setenv("SANDBOX_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_DOCKER_EXECUTABLE", str(docker))
    monkeypatch.setenv("SANDBOX_PYTHON_IMAGE", "python:3.12-slim@sha256:" + "a" * 64)
    monkeypatch.setattr(sandbox_client, "execution_status", lambda: {
        "available": True, "consent_enabled": True,
        "runtime_configured": True, "execution_enabled": True,
    })
    monkeypatch.setattr(sandbox_client, "execute_test", lambda *args, **kwargs: {
        "execution_status": "cancelled", "exit_code": None,
        "stdout": "", "stderr": "", "duration_ms": 1, "reason": "cancelled",
    })

    class Context:
        task_id = 206
        worker_id = "test-worker"
        lease_epoch = 1
        def checkpoint(self, value): pass
        def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
            return None
        @contextmanager
        def mutation_guard(self, *, expected_task_type, expected_payload):
            yield lambda: None
        def control_status(self): return "running"

    result = handle_candidate_sandbox_review(
        {"candidate_id": candidate_id, "content_sha256": digest, "test_plan_sha256": _test_plan_hash(candidate_id), "request_id": "sandbox-cancelled"},
        None, Context(),
    )
    assert result["status"] == "unavailable"
    assert result["failure_experience"] is None
    from app.experience import list_experiences
    assert not any(f"Candidate {candidate_id}" in item["problem"] for item in list_experiences(status="failed"))


def test_candidate_sandbox_expected_stdout_mismatch_is_a_failed_test(review_store, monkeypatch, tmp_path):
    from app.learning_review_tasks import handle_candidate_sandbox_review
    from app.modules.learning.infrastructure import sandbox_client

    content = "Lesson under test."
    candidate_id, _job_id = _candidate(content=content)
    digest = hashlib.sha256(content.encode()).hexdigest()
    with db.learning_connection() as connection:
        connection.execute(
            "UPDATE temporary_knowledge_candidates SET test_plan_json=? WHERE id=?",
            (json.dumps({"version": 2, "oracle_reviewed": True, "tests": [{
                "name": "exact-output", "python_test_code": "print('actual')", "expected_stdout": "expected",
            }]}), candidate_id),
        )
    docker = tmp_path / "docker"
    docker.write_text("test executable", encoding="utf-8")
    monkeypatch.setenv("SANDBOX_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_DOCKER_EXECUTABLE", str(docker))
    monkeypatch.setenv("SANDBOX_PYTHON_IMAGE", "python:3.12-slim@sha256:" + "a" * 64)
    monkeypatch.setattr(sandbox_client, "execution_status", lambda: {
        "available": True, "consent_enabled": True,
        "runtime_configured": True, "execution_enabled": True,
    })
    monkeypatch.setattr(sandbox_client, "execute_test", lambda *args, **kwargs: {
        "execution_status": "succeeded", "exit_code": 0,
        "stdout": "actual", "stderr": "", "duration_ms": 1, "reason": None,
    })

    class Context:
        task_id = 204
        worker_id = "test-worker"
        lease_epoch = 1
        def checkpoint(self, value): pass
        def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
            return None
        @contextmanager
        def mutation_guard(self, *, expected_task_type, expected_payload):
            yield lambda: None
        def control_status(self): return "running"

    result = handle_candidate_sandbox_review(
        {"candidate_id": candidate_id, "content_sha256": digest, "test_plan_sha256": _test_plan_hash(candidate_id), "request_id": "sandbox-mismatch"},
        None, Context(),
    )
    assert result["status"] == "failed"
    assert result["outcomes"][0]["passed"] is False
    assert result["failure_experience"]["created"] is True
    with db.learning_connection() as connection:
        candidate = connection.execute(
            "SELECT status, trust_level, learning_status FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
        attempt = connection.execute(
            "SELECT status FROM knowledge_review_attempts WHERE candidate_id=? ORDER BY id DESC LIMIT 1",
            (candidate_id,),
        ).fetchone()
        ledger_run = connection.execute(
            "SELECT channel, status FROM learning_candidate_channel_runs WHERE candidate_id=? AND channel='sandbox'",
            (candidate_id,),
        ).fetchone()
    experience_record = experience.get_experience(result["failure_experience"]["experience_id"])
    assert tuple(candidate) == ("awaiting_test", "L0", "unverified")
    assert attempt["status"] == "failed"
    assert tuple(ledger_run) == ("sandbox", "failed")
    assert experience_record["status"] == "failed"
    assert f"Candidate {candidate_id}" in experience_record["problem"]
    assert experience_record["test_results"][0]["passed"] is False
    from app.experience import search_relevant_failures
    warnings = search_relevant_failures("sandbox test candidate", limit=5)
    assert any(item["id"] == result["failure_experience"]["experience_id"] for item in warnings)

    from app import learning_candidate_experiences
    repeated = learning_candidate_experiences.record_candidate_test_failure(
        candidate_id,
        topic="Python candidate review",
        content_sha256=digest,
        test_plan_sha256=_test_plan_hash(candidate_id),
        outcomes=result["outcomes"],
    )
    assert repeated["created"] is False
    assert repeated["experience_id"] == result["failure_experience"]["experience_id"]



def test_failed_web_and_peer_channels_become_idempotent_searchable_warnings(review_store, monkeypatch):
    from app import learning_candidate_experiences
    from app.experience import search_relevant_failures

    candidate_id, _job_id = _candidate(topic="Python HTTP retry review")
    checkpoints = []

    class Context:
        task_id = 901
        worker_id = "test-worker"
        lease_epoch = 1
        def checkpoint(self, value): checkpoints.append(value)
        def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
            return None
        @contextmanager
        def mutation_guard(self, *, expected_task_type, expected_payload):
            yield lambda: None

    monkeypatch.setattr(review, "research_candidate_online", lambda *args, **kwargs: {
        "status": "failed", "error_type": "SourceFetchError"
    })
    monkeypatch.setattr(review, "consult_configured_peer_ais", lambda *args, **kwargs: {
        "status": "unavailable", "error_type": "ProviderTimeout"
    })

    result = handle_candidate_review(
        {"candidate_id": candidate_id, "query": "Python HTTP retry", "web_mode": "search"},
        None,
        Context(),
    )

    assert result["promoted"] is False
    assert result["channels"]["web_research"]["status"] == "failed"
    assert result["channels"]["peer_ai"]["status"] == "unavailable"
    with db.learning_connection() as connection:
        candidate = connection.execute(
            "SELECT status, trust_level, learning_status FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
    experiences = [
        item for item in experience.list_experiences(limit=5000)
        if item["problem"].startswith(f"Candidate {candidate_id} ")
    ]
    assert tuple(candidate) == ("awaiting_test", "L0", "unverified")
    assert len(experiences) == 2
    assert all(item["status"] == "failed" for item in experiences)
    assert any("web research failure" in item["topic"].lower() for item in experiences)
    assert any("peer-ai review failure" in item["topic"].lower() for item in experiences)
    warnings = search_relevant_failures("Python HTTP retry review peer AI web research", limit=3)
    assert {item["id"] for item in warnings}.issuperset({int(item["id"]) for item in experiences})

    digest = hashlib.sha256(b"content").hexdigest()
    duplicate = learning_candidate_experiences.record_candidate_channel_failure(
        candidate_id,
        topic="Python HTTP retry review",
        content_sha256=digest,
        channel="research_web",
        status="failed",
        error_type="SourceFetchError",
    )
    repeated = learning_candidate_experiences.record_candidate_channel_failure(
        candidate_id,
        topic="Python HTTP retry review",
        content_sha256=digest,
        channel="research_web",
        status="failed",
        error_type="SourceFetchError",
    )
    assert duplicate["created"] is True
    assert repeated["created"] is False
    assert duplicate["experience_id"] == repeated["experience_id"]


def test_sandbox_worker_revalidates_curated_oracle_before_execution(review_store, monkeypatch):
    from app.modules.learning.infrastructure import sandbox_client
    from app.learning_review_tasks import handle_candidate_sandbox_review
    from app.learning_review_tasks import PermanentCandidateReviewError

    content = "Python can parse JSON."
    candidate_id, _job_id = _candidate(content=content)
    digest = hashlib.sha256(content.encode()).hexdigest()
    plan = {
        "version": 3,
        "oracle_reviewed": True,
        "review_note": "A previously saved plan has an oracle reference.",
        "tests": [{
            "name": "tampered-oracle-claim",
            "objective": "Check a curated Python reference claim.",
            "expected_result": "The curated claim must be present in the candidate.",
            "python_test_code": "print('reviewed')",
            "expected_stdout": "reviewed",
            "oracle_id": "python.json-decode-error",
            "oracle_version": 1,
            "claim": "Python's json.loads raises JSONDecodeError when the input is not a valid JSON document.",
        }],
    }
    with db.learning_connection() as connection:
        connection.execute(
            "UPDATE temporary_knowledge_candidates SET test_plan_json=? WHERE id=?",
            (json.dumps(plan), candidate_id),
        )
    monkeypatch.setattr(
        sandbox_client,
        "execute_test",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("sandbox must not run")),
    )

    class Context:
        task_id = 902
        worker_id = "test-worker"
        lease_epoch = 1
        def checkpoint(self, value): pass
        def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
            return None
        @contextmanager
        def mutation_guard(self, *, expected_task_type, expected_payload):
            yield lambda: None
        def control_status(self): return "running"

    with pytest.raises(PermanentCandidateReviewError, match="Curated oracle validation failed closed"):
        handle_candidate_sandbox_review(
            {
                "candidate_id": candidate_id,
                "content_sha256": digest,
                "test_plan_sha256": _test_plan_hash(candidate_id),
                "request_id": "oracle-worker-recheck",
            },
            None,
            Context(),
        )


def test_peer_provider_blocks_https_private_ip_before_network_request(review_store, monkeypatch):
    candidate_id, _job_id = _candidate()
    monkeypatch.setenv("PEER_AI_PROVIDERS_JSON", json.dumps([{
        "provider": "private-endpoint",
        "base_url": "https://10.20.30.40/v1",
        "model": "review-model",
    }]))
    monkeypatch.setattr(
        review.urllib.request, "urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("private endpoint must never be contacted")),
    )

    result = review.consult_configured_peer_ais(candidate_id)

    assert result["status"] == "unavailable"
    assert result["consulted"] == 0
    assert result["errors"][0]["error"] == "peer_endpoint_must_resolve_only_to_public_addresses"


def test_peer_provider_blocks_public_hostname_resolving_to_private_ip(review_store, monkeypatch):
    candidate_id, _job_id = _candidate()
    monkeypatch.setenv("PEER_AI_PROVIDERS_JSON", json.dumps([{
        "provider": "rebinding-endpoint",
        "base_url": "https://peer.example.test/v1",
        "model": "review-model",
    }]))
    monkeypatch.setattr(
        review.socket, "getaddrinfo",
        lambda *args, **kwargs: [
            (2, 1, 6, "", ("192.168.1.9", 443)),
        ],
    )
    monkeypatch.setattr(
        review.urllib.request, "urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("private resolution must never be contacted")),
    )

    result = review.consult_configured_peer_ais(candidate_id)

    assert result["status"] == "unavailable"
    assert result["consulted"] == 0
    assert result["errors"][0]["error"] == "peer_endpoint_must_resolve_only_to_public_addresses"


def test_review_retry_reclaims_running_channel_and_charges_each_attempt_once(review_store, monkeypatch):
    from app import learning_candidate_channels, learning_durable_budget
    from app.learning_review_tasks import RetryableCandidateReviewError

    candidate_id, job_id = _candidate()
    calls = {"web": 0, "peer": 0, "finish": 0}
    monkeypatch.setattr(
        review, "research_candidate_online",
        lambda *args, **kwargs: calls.__setitem__("web", calls["web"] + 1) or {"status": "completed"},
    )
    monkeypatch.setattr(
        review, "consult_configured_peer_ais",
        lambda *args, **kwargs: calls.__setitem__("peer", calls["peer"] + 1) or {"status": "unconfigured"},
    )
    original_finish = learning_candidate_channels.finish_channel_run

    def fail_first_finish(*args, **kwargs):
        calls["finish"] += 1
        if calls["finish"] == 1:
            raise learning_candidate_channels.CandidateChannelStorageError("simulated crash before durable completion")
        return original_finish(*args, **kwargs)

    monkeypatch.setattr(learning_candidate_channels, "finish_channel_run", fail_first_finish)

    class Context:
        task_id = 909
        worker_id = "test-worker"
        lease_epoch = 1
        def checkpoint(self, value): pass
        def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
            return None
        @contextmanager
        def mutation_guard(self, *, expected_task_type, expected_payload):
            yield lambda: None

    payload = {"candidate_id": candidate_id, "query": "Python retry recovery", "web_mode": "search"}
    with pytest.raises(RetryableCandidateReviewError, match="ledger is temporarily unavailable"):
        handle_candidate_review(payload, None, Context())

    # A retry reclaims the unfinished web run with a new attempt generation.
    # Its budget reservation is distinct, bounded, and durable.
    result = handle_candidate_review(payload, None, Context())
    assert result["promoted"] is False
    assert calls == {"web": 2, "peer": 1, "finish": 3}
    budget_after_retry = learning_durable_budget.get_job_budget(job_id)
    assert budget_after_retry["calls_used"] == 5
    assert budget_after_retry["predict_tokens_reserved"] == 8100

    # Re-delivery after both terminal results is idempotent: no action or charge repeats.
    repeated = handle_candidate_review(payload, None, Context())
    assert repeated["channels"] == result["channels"]
    assert calls == {"web": 2, "peer": 1, "finish": 3}
    budget_after_repeat = learning_durable_budget.get_job_budget(job_id)
    assert budget_after_repeat["calls_used"] == 5
    assert budget_after_repeat["predict_tokens_reserved"] == 8100


def test_peer_request_bypasses_ambient_proxy_configuration(review_store, monkeypatch):
    candidate_id, _job_id = _candidate()
    monkeypatch.setenv("PEER_AI_PROVIDERS_JSON", json.dumps([{
        "provider": "public-peer",
        "base_url": "https://peer.example.test/v1",
        "model": "review-model",
    }]))
    monkeypatch.setattr(
        review.socket, "getaddrinfo",
        lambda *_args, **_kwargs: [(2, 1, 6, "", ("8.8.8.8", 443))],
    )
    captured = {}

    class FakeResponse:
        def __enter__(self):
            return self
        def __exit__(self, *_args):
            return False
        def read(self, _limit):
            answer = json.dumps({"stance": "mixed", "claims": [], "citations": []})
            return json.dumps({"choices": [{"message": {"content": answer}}]}).encode()

    class FakeOpener:
        def open(self, request, *, timeout):
            captured["request"] = request
            captured["timeout"] = timeout
            return FakeResponse()

    def fake_build_opener(*handlers):
        captured["handlers"] = handlers
        return FakeOpener()

    monkeypatch.setattr(review, "_build_peer_opener", fake_build_opener)

    result = review.consult_configured_peer_ais(candidate_id)

    assert result["consulted"] == 1
    assert captured["timeout"] == 15
    proxy_handlers = [
        handler for handler in captured["handlers"]
        if isinstance(handler, review.urllib.request.ProxyHandler)
    ]
    assert len(proxy_handlers) == 1
    assert proxy_handlers[0].proxies == {}
    pinned_handlers = [
        handler for handler in captured["handlers"]
        if isinstance(handler, review.PinnedHTTPSHandler)
    ]
    assert len(pinned_handlers) == 1
    assert pinned_handlers[0]._resolver("https://peer.example.test/v1/chat/completions") == "8.8.8.8"
    redirect_handlers = [
        handler for handler in captured["handlers"]
        if isinstance(handler, review._RejectPeerRedirectHandler)
    ]
    assert len(redirect_handlers) == 1
    assert redirect_handlers[0].redirect_request(
        None, None, 302, "Found", {}, "https://other.example/"
    ) is None



def test_sandbox_retry_after_terminal_ledger_write_failure_is_bounded_and_idempotent(
    review_store, monkeypatch, tmp_path
):
    from app import learning_candidate_channels, learning_durable_budget
    from app.learning_review_tasks import handle_candidate_sandbox_review
    from app.modules.learning.infrastructure import sandbox_client
    from app.learning_review_tasks import RetryableCandidateReviewError

    content = "A candidate whose sandbox result must survive a worker crash."
    candidate_id, job_id = _candidate(content=content)
    digest = hashlib.sha256(content.encode()).hexdigest()
    plan = {
        "version": 2,
        "oracle_reviewed": True,
        "tests": [{
            "name": "recovery",
            "python_test_code": "print('ok')",
            "expected_stdout": "ok",
        }],
    }
    with db.learning_connection() as connection:
        connection.execute(
            "UPDATE temporary_knowledge_candidates SET test_plan_json=? WHERE id=?",
            (json.dumps(plan), candidate_id),
        )

    docker = tmp_path / "docker"
    docker.write_text("test executable", encoding="utf-8")
    monkeypatch.setenv("SANDBOX_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_DOCKER_EXECUTABLE", str(docker))
    monkeypatch.setenv("SANDBOX_PYTHON_IMAGE", "python:3.12-slim@sha256:" + "a" * 64)
    monkeypatch.setattr(sandbox_client, "execution_status", lambda: {
        "available": True, "consent_enabled": True,
        "runtime_configured": True, "execution_enabled": True,
    })
    sandbox_calls = []
    monkeypatch.setattr(
        sandbox_client, "execute_test",
        lambda source, **kwargs: (
            sandbox_calls.append(source) or {
                "execution_status": "succeeded", "exit_code": 0,
                "stdout": "ok", "stderr": "", "duration_ms": 1, "reason": None,
            }
        ),
    )

    original_finish = learning_candidate_channels.finish_channel_run
    finish_calls = []

    def fail_first_terminal_write(*args, **kwargs):
        finish_calls.append(1)
        if len(finish_calls) == 1:
            raise learning_candidate_channels.CandidateChannelStorageError(
                "simulated worker crash before terminal ledger commit"
            )
        return original_finish(*args, **kwargs)

    monkeypatch.setattr(
        learning_candidate_channels, "finish_channel_run", fail_first_terminal_write
    )

    class Context:
        task_id = 991
        worker_id = "test-worker"
        lease_epoch = 1
        def checkpoint(self, value): pass
        def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
            return None
        @contextmanager
        def mutation_guard(self, *, expected_task_type, expected_payload):
            yield lambda: None
        def control_status(self): return "running"

    payload = {
        "candidate_id": candidate_id,
        "content_sha256": digest,
        "test_plan_sha256": _test_plan_hash(candidate_id),
        "request_id": "sandbox-crash-recovery",
    }

    with pytest.raises(RetryableCandidateReviewError, match="ledger is temporarily unavailable"):
        handle_candidate_sandbox_review(payload, None, Context())

    # The unfinished ledger entry is reclaimed with a new generation. The
    # repeat execution is charged separately, so crashes cannot bypass budget.
    recovered = handle_candidate_sandbox_review(payload, None, Context())
    assert recovered["status"] == "completed"
    assert recovered["promoted"] is False
    assert sandbox_calls == ["print('ok')", "print('ok')"]
    assert len(finish_calls) == 2
    budget = learning_durable_budget.get_job_budget(job_id)
    assert budget["calls_used"] == 2

    # A terminal redelivery reuses the durable result and spends nothing.
    repeated = handle_candidate_sandbox_review(payload, None, Context())
    assert repeated["status"] == "completed"
    assert repeated["outcomes"] == recovered["outcomes"]
    assert sandbox_calls == ["print('ok')", "print('ok')"]
    assert len(finish_calls) == 2
    assert learning_durable_budget.get_job_budget(job_id)["calls_used"] == 2

    with db.learning_connection() as connection:
        candidate = connection.execute(
            "SELECT status, trust_level, learning_status FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
    assert tuple(candidate) == ("awaiting_test", "L0", "unverified")



def test_sandbox_failure_experience_persistence_retries_without_rerunning_test(
    review_store, monkeypatch, tmp_path
):
    from app import learning_candidate_channels, learning_candidate_experiences, learning_durable_budget
    from app.learning_review_tasks import handle_candidate_sandbox_review
    from app.modules.learning.infrastructure import sandbox_client
    from app.learning_review_tasks import RetryableCandidateReviewError

    content = "A candidate with a deterministic failing test."
    candidate_id, job_id = _candidate(content=content)
    digest = hashlib.sha256(content.encode()).hexdigest()
    plan = {
        "version": 2,
        "oracle_reviewed": True,
        "tests": [{
            "name": "expected-mismatch",
            "python_test_code": "print('actual')",
            "expected_stdout": "expected",
        }],
    }
    with db.learning_connection() as connection:
        connection.execute(
            "UPDATE temporary_knowledge_candidates SET test_plan_json=? WHERE id=?",
            (json.dumps(plan), candidate_id),
        )
    docker = tmp_path / "docker"
    docker.write_text("test executable", encoding="utf-8")
    monkeypatch.setenv("SANDBOX_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_DOCKER_EXECUTABLE", str(docker))
    monkeypatch.setenv("SANDBOX_PYTHON_IMAGE", "python:3.12-slim@sha256:" + "a" * 64)
    monkeypatch.setattr(sandbox_client, "execution_status", lambda: {
        "available": True, "consent_enabled": True,
        "runtime_configured": True, "execution_enabled": True,
    })
    sandbox_calls = []
    monkeypatch.setattr(
        sandbox_client, "execute_test",
        lambda source, **kwargs: (
            sandbox_calls.append(source) or {
                "execution_status": "succeeded", "exit_code": 0,
                "stdout": "actual", "stderr": "", "duration_ms": 1, "reason": None,
            }
        ),
    )

    original_record = learning_candidate_experiences.record_candidate_test_failure
    experience_calls = []

    def fail_first_experience_write(*args, **kwargs):
        experience_calls.append(1)
        if len(experience_calls) == 1:
            raise OSError("simulated storage interruption after terminal test result")
        return original_record(*args, **kwargs)

    monkeypatch.setattr(
        learning_candidate_experiences,
        "record_candidate_test_failure",
        fail_first_experience_write,
    )

    class Context:
        task_id = 992
        worker_id = "test-worker"
        lease_epoch = 1
        def checkpoint(self, value): pass
        def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
            return None
        @contextmanager
        def mutation_guard(self, *, expected_task_type, expected_payload):
            yield lambda: None
        def control_status(self): return "running"

    payload = {
        "candidate_id": candidate_id,
        "content_sha256": digest,
        "test_plan_sha256": _test_plan_hash(candidate_id),
        "request_id": "sandbox-experience-recovery",
    }
    with pytest.raises(RetryableCandidateReviewError, match="failure was recorded"):
        handle_candidate_sandbox_review(payload, None, Context())

    # The test result is already terminal. Retry must repair the missing
    # experience record without repeating the sandbox side effect.
    recovered = handle_candidate_sandbox_review(payload, None, Context())
    assert recovered["status"] == "failed"
    assert recovered["failure_experience"]["created"] is True
    assert sandbox_calls == ["print('actual')"]
    assert len(experience_calls) == 2
    assert learning_durable_budget.get_job_budget(job_id)["calls_used"] == 1

    repeated = handle_candidate_sandbox_review(payload, None, Context())
    assert repeated["failure_experience"]["created"] is False
    assert sandbox_calls == ["print('actual')"]
    assert learning_durable_budget.get_job_budget(job_id)["calls_used"] == 1

    with db.learning_connection() as connection:
        ledger = connection.execute(
            "SELECT status FROM learning_candidate_channel_runs WHERE candidate_id=? AND channel='sandbox'",
            (candidate_id,),
        ).fetchone()
        candidate = connection.execute(
            "SELECT status, trust_level, learning_status FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
    experiences = [
        item for item in experience.list_experiences(limit=5000)
        if item["problem"].startswith(f"Candidate {candidate_id} ")
    ]
    assert ledger["status"] == "failed"
    assert len(experiences) == 1
    assert tuple(candidate) == ("awaiting_test", "L0", "unverified")
