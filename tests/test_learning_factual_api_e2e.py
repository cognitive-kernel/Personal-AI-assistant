import hashlib
import json
import time
from contextlib import contextmanager

from app import db, learning, learning_review_channels as review
from app.modules.knowledge.api import factual_routes as claim_review
from app.modules.knowledge import repository as knowledge_repository
from app.main import app
from tests.module_http_adapters import (
    bridge_learning_knowledge,
    bridge_learning_experience,
    live_host_app_client,
)


def test_learning_api_to_worker_persists_factual_claim_with_provenance(tmp_path, monkeypatch):
    bridge_learning_knowledge(monkeypatch, learning)
    bridge_learning_experience(monkeypatch)
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "task-runtime.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "task-runtime.lock"))
    monkeypatch.delenv("TASK_RUNTIME_API_BASE_URL", raising=False)
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(tmp_path / "knowledge.db"))
    monkeypatch.setattr(
        db.defaults, "cloud_resources_db_path", str(tmp_path / "cloud_resources.db")
    )
    monkeypatch.setattr(
        "app.cloud_resources.ensure_daily_discovery_scheduled",
        lambda: {"status": "disabled_for_test"},
    )

    url = "https://docs.python.org/3/library/stdtypes.html"
    excerpt = (
        "Python lists are mutable sequences. Their elements can be changed after "
        "creation, while indexed access preserves their defined order."
    )
    source_chunk = (
        f"Source title: Python sequence types\n"
        f"Source URL: {url}\n"
        f"Content:\n{excerpt}"
    )
    source_hash = hashlib.sha256(source_chunk.encode("utf-8")).hexdigest()

    def discover(job_id, _topic, *, task_context=None, expected_task_type=None, expected_payload=None):
        assert task_context is not None
        with learning.learning_connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            task_context.assert_current(
                conn,
                expected_task_type=expected_task_type,
                expected_payload=expected_payload,
            )
            conn.execute(
                "INSERT INTO learning_source_text(job_id, content) VALUES (?, ?)",
                (job_id, source_chunk),
            )
            conn.execute(
                """INSERT INTO learning_evidence(
                       job_id, evidence_type, source_ref, content_hash, note
                   ) VALUES (?, 'web_page', ?, ?, ?)""",
                (job_id, url, source_hash, "Captured test fixture; not independently verified."),
            )
        return source_chunk, "web_retrieved"

    generated_lesson = {
        "lesson": (
            "Python lists are mutable ordered sequences. Each item has an index. "
            "A program can replace an item without creating a new list. This behavior "
            "is useful when a collection must be updated in place."
        ),
        "learning_outcomes": [
            "Describe list mutability",
            "Explain indexed access",
            "Identify an in-place update",
        ],
        "questions": [
            "What does mutable mean?",
            "How is an item selected?",
            "Can a list item be replaced?",
        ],
        "answer_key": [
            "Its items can be changed after creation.",
            "An index selects a position.",
            "Assigning a new value replaces the existing list item.",
        ],
        "rubric": [
            {"criteria": [
                {"id": "mutability", "weight": 1, "accepted_phrases": ["items can be changed after creation", "items can be modified after creation"]},
                {"id": "timing", "weight": 1, "accepted_phrases": ["after creation", "after the list is created"]},
            ]},
            {"criteria": [
                {"id": "index", "weight": 1, "accepted_phrases": ["index selects a position", "an index selects a position"]},
                {"id": "position", "weight": 1, "accepted_phrases": ["selects a position", "selects the position"]},
            ]},
            {"criteria": [
                {"id": "assignment", "weight": 1, "accepted_phrases": ["assigning a new value", "assign a new value"]},
                {"id": "replacement", "weight": 1, "accepted_phrases": ["replaces the existing list item", "replace the existing item"]},
            ]},
        ],
    }
    monkeypatch.setattr(learning, "_discover_and_store_sources", discover)
    monkeypatch.setattr(
        learning,
        "_indexed_knowledge_for_topic",
        lambda _topic: [{
            "title": "Python list reference",
            "url": "https://learn.microsoft.com/en-us/sql/",
            "content": "Retrieved index excerpt; not independently verified.",
            "retrieval": "sqlite_fts5",
        }],
    )
    captured_requests = []

    def fake_request(_path, payload, **_kwargs):
        captured_requests.append(payload)
        return {"message": {"content": json.dumps(generated_lesson)}}

    monkeypatch.setattr(learning, "_request", fake_request)
    monkeypatch.setattr(
        learning,
        "evaluate_learning_value",
        lambda *_args, **_kwargs: {
            "accepted": True,
            "score": 95,
            "reasons": [],
        },
    )
    monkeypatch.setattr(
        learning.knowledge_client,
        "review_answer_claims",
        lambda *_args, **_kwargs: {
            "passed": True,
            "overall": "supported",
            "claims": [{
                "claim": "Python lists are mutable sequences.",
                "verdict": "supported",
                "evidence_urls": [url],
                "evidence_quotes": [{"url": url, "quote": excerpt}],
                "reason": "The captured excerpt supports mutability.",
            }],
            "source_conflicts": [],
            "error": None,
            "reviewer": "local_ollama_model_assisted_not_independent",
        },
    )

    with live_host_app_client(monkeypatch, app) as client:
        response = client.post(
            "/api/learning/jobs",
            json={"topic": "Python list behavior"},
        )
        assert response.status_code == 202
        created = response.json()
        assert created["status"] in {"queued", "running", "completed"}
        assert isinstance(created.get("task_id"), int)

        deadline = time.monotonic() + 45.0
        task = None
        while time.monotonic() < deadline:
            task_response = client.get(f"/api/tasks/{created['task_id']}")
            assert task_response.status_code == 200
            task = task_response.json()
            if task["status"] in {"succeeded", "failed", "cancelled"}:
                break
            time.sleep(0.05)

        assert task is not None
        assert task["status"] == "succeeded", f"task status={task.get('status')!r}; task error={task.get('error')!r}"
        finished = client.get(f"/api/learning/jobs?limit=20")
        assert finished.status_code == 200
        job = next(item for item in finished.json()["jobs"] if item["id"] == created["id"])
        assert job["status"] == "completed"

        detail_response = client.get(f"/api/learning/jobs/{created['id']}")
        assert detail_response.status_code == 200
        detail = detail_response.json()
        assert detail["quality"]["accepted"] is True
        assert detail["quality"]["score"] == 95
        assert detail["quality"]["assessment_rubric_status"] == "available"
        assert "rubric" not in detail["assessment"]
        assert "rubric_version" not in detail["assessment"]
        generation = detail["quality"]["generation_provenance"]
        prompt_payload = json.loads(captured_requests[0]["messages"][1]["content"])
        assert "Retrieved index excerpt; not independently verified." in prompt_payload["indexed_knowledge_context"]
        assert "and rubric" in prompt_payload["instruction"]
        assert prompt_payload["indexed_knowledge_sources"] == [{
            "title": "Python list reference",
            "url": "https://learn.microsoft.com/en-us/sql/",
            "retrieval": "sqlite_fts5",
        }]
        assert "not independently verified facts" in prompt_payload["indexed_knowledge_policy"]
        assert generation["prompt_version"] == learning.LESSON_GENERATION_PROMPT_VERSION
        assert len(generation["prompt_sha256"]) == 64
        assert generation["repair_prompt_sha256"] is None
        assert generation["attempt_count"] == 1
        assert generation["model_id"]
        assert generation["model_digest"] is None
        assert len(detail["assessment"]["questions"]) == 3
        assert len(detail["assessment"]["learning_outcomes"]) == 3
        # The answer key remains hidden until an assessment attempt exists.
        assert "answer_key" not in detail["assessment"]
        evidence_types = {item["evidence_type"] for item in detail["evidence"]}
        assert {"web_page", "model_output"} <= evidence_types

        assessment_payload = {
            "answers": generated_lesson["answer_key"],
            "idempotency_key": "api-e2e-assessment-key-0001",
        }
        attempt_response = client.post(
            f"/api/learning/jobs/{created['id']}/assessment",
            json=assessment_payload,
        )
        assert attempt_response.status_code == 200
        assert attempt_response.json()["score"] == 100
        assert attempt_response.json()["scoring_method"] == "rubric_concept_coverage_v1"
        replay_response = client.post(
            f"/api/learning/jobs/{created['id']}/assessment",
            json=assessment_payload,
        )
        assert replay_response.status_code == 200
        assert replay_response.json()["idempotent_replay"] is True
        assert replay_response.json()["attempt_id"] == attempt_response.json()["attempt_id"]
        refreshed = client.get(f"/api/learning/jobs/{created['id']}").json()
        assert refreshed["assessment_attempts"][0]["score"] == 100

        with db.learning_connection() as conn:
            stored_source = conn.execute(
                "SELECT content FROM learning_source_text WHERE job_id=?",
                (created["id"],),
            ).fetchone()
        with knowledge_repository.connection() as conn:
            claims = conn.execute(
                """SELECT id, claim, evidence_level, lifecycle_status
                   FROM factual_knowledge WHERE claim=?""",
                ("Python lists are mutable sequences.",),
            ).fetchall()
            evidence = conn.execute(
                """SELECT source_ref, source_hash, source_type, applicability_json
                   FROM factual_evidence WHERE knowledge_id=?""",
                (claims[0]["id"],),
            ).fetchall() if claims else []

        assert stored_source["content"] == source_chunk
        assert len(claims) == 1
        assert claims[0]["evidence_level"] == "L0_raw"
        assert claims[0]["lifecycle_status"] == "unverified"
        assert len(evidence) == 1
        assert evidence[0]["source_ref"] == url
        assert evidence[0]["source_hash"] == hashlib.sha256(excerpt.encode("utf-8")).hexdigest()
        assert evidence[0]["source_type"] == "official_docs"
        applicability = json.loads(evidence[0]["applicability_json"])
        assert applicability["model_assisted_review_only"] is True
        assert applicability["independent_verification"] is False

        # The same durable ledger includes initial generation and the optional
        # web-source claim review before later candidate-review work is queued.
        from app.learning_durable_budget import get_job_budget
        generation_budget = get_job_budget(created["id"])
        assert generation_budget["calls_used"] == 2
        assert generation_budget["predict_tokens_reserved"] == 4900

        with db.learning_connection() as conn:
            candidate = conn.execute(
                "SELECT id FROM temporary_knowledge_candidates WHERE job_id=?",
                (created["id"],),
            ).fetchone()
        assert candidate is not None
        from app.learning_review_tasks import handle_candidate_review
        monkeypatch.setattr(
            review, "research_candidate_online",
            lambda *_args, **_kwargs: {"status": "unavailable"},
        )
        monkeypatch.setattr(
            review, "consult_configured_peer_ais",
            lambda *_args, **_kwargs: {"status": "unconfigured"},
        )

        class ReviewContext:
            task_id = 991
            worker_id = "test-worker"
            lease_epoch = 1
            def checkpoint(self, _value): pass

            def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
                return None
            @contextmanager
            def mutation_guard(self, *, expected_task_type, expected_payload):
                yield lambda: None

        review_result = handle_candidate_review(
            {"candidate_id": int(candidate["id"]), "query": "Python list behavior", "web_mode": "search"},
            None,
            ReviewContext(),
        )
        assert review_result["promoted"] is False
        final_budget = get_job_budget(created["id"])
        assert final_budget["calls_used"] == 3
        assert final_budget["predict_tokens_reserved"] == 6700
        assert final_budget["scope"] == "durable_single_learning_job_across_generation_and_review_channels"



def test_learning_repair_attempt_records_both_prompt_fingerprints(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    bridge_learning_knowledge(monkeypatch, learning)
    bridge_learning_knowledge(monkeypatch, learning)
    monkeypatch.setattr(
        learning, "detect_hardware",
        lambda: {"logical_cpu_count": 4, "total_ram_gb": 16, "available_ram_gb": 12},
    )
    generated = {
        "lesson": "Python decorators wrap callables and can add reusable behavior. A wrapper receives arguments, invokes the original function, and returns its result. The at-sign syntax applies the decorator when a function is defined. The functools.wraps helper preserves useful metadata. For example, a timing decorator can record how long a function takes. This is useful when the same behavior is needed across several functions.",
        "learning_outcomes": ["Describe a decorator", "Explain wrapper behavior", "Identify a use case"],
        "questions": ["What does a decorator wrap?", "What does a wrapper do?", "When is a decorator useful?"],
        "answer_key": ["A callable.", "It calls the original and returns the result.", "For reusable behavior."],
    }
    calls = []
    monkeypatch.setattr(
        learning, "_request",
        lambda _path, payload, **_kwargs: calls.append(payload) or {
            "message": {"content": json.dumps(generated, ensure_ascii=False)}
        },
    )
    quality_results = iter([
        {"accepted": False, "score": 40, "reasons": ["lesson too short"]},
        {"accepted": True, "score": 90, "reasons": []},
    ])
    monkeypatch.setattr(learning, "evaluate_learning_value", lambda *_args, **_kwargs: next(quality_results))
    job = learning.create_job("Python decorators", source_text="Official source excerpt about decorators.")
    learning.run_job(job["id"])
    finished = learning.get_job(job["id"])
    provenance = finished["quality"]["generation_provenance"]
    assert finished["status"] == "completed"
    assert len(calls) == 2
    assert provenance["prompt_version"] == learning.LESSON_GENERATION_PROMPT_VERSION
    assert len(provenance["prompt_sha256"]) == 64
    assert len(provenance["repair_prompt_sha256"]) == 64
    assert provenance["prompt_sha256"] != provenance["repair_prompt_sha256"]
    assert provenance["attempt_count"] == 2
