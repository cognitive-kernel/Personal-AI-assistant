import hashlib
import json
from types import SimpleNamespace
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient

from app import db, learning, knowledge_lifecycle, task_manager
from app.task_worker import TaskContext
from app.main import app
from app.modules.learning.infrastructure import review_client as learning_review_client
from app.modules.task_runtime.infrastructure import database as task_runtime_database

_REVIEWERS = [
    {"reviewer_id": "reviewer-one", "model_id": "model-one", "digest": "digest-one", "provider_id": "test", "model": "model-one", "kind": "test"},
    {"reviewer_id": "reviewer-two", "model_id": "model-two", "digest": "digest-two", "provider_id": "test", "model": "model-two", "kind": "test"},
]


@pytest.fixture
def lifecycle_store(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "task_runtime.sqlite3"))
    db.init_databases()
    client = TestClient(app, client=("127.0.0.1", 12345))
    monkeypatch.setenv("LEARNING_API_BASE_URL", "http://127.0.0.1:8124")

    class _Response:
        def __init__(self, content):
            self._content = content

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit):
            return self._content

    class _Opener:
        def open(self, request, timeout):
            path = urlsplit(request.full_url).path
            payload = json.loads(request.data.decode("utf-8")) if request.data else None
            if request.get_method() == "GET":
                response = client.get(path)
            else:
                response = client.post(path, json=payload)
            return _Response(response.content)

    monkeypatch.setattr(
        learning_review_client, "build_opener", lambda *_args: _Opener()
    )
    return client


def _candidate(job_id: int, *, status: str = "awaiting_test") -> tuple[int, str]:
    content = "Temporary lesson requiring independent source and model review."
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    with learning.learning_connection() as connection:
        connection.execute(
            """INSERT INTO knowledge_items(topic, content, source_kind, version, status, job_id)
               VALUES (?, ?, ?, ?, 'unverified', ?)""",
            ("Lifecycle topic", content, "web_retrieved", 1, job_id),
        )
        cursor = connection.execute(
            """INSERT INTO temporary_knowledge_candidates(
                   job_id, topic, content, source_kind, source_urls_json,
                   content_sha256, quality_report_json, status, test_results_json
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (job_id, "Lifecycle topic", content, "web_retrieved",
             json.dumps(["https://docs.example.test/topic"]),
             digest, json.dumps({"accepted": True}), status, "[]"),
        )
        return int(cursor.lastrowid), digest


def test_stale_validation_task_cannot_append_candidate_review(lifecycle_store):
    job = learning.create_job("Stale lifecycle review")
    candidate_id, digest = _candidate(job["id"])
    payload = {"candidate_id": candidate_id, "candidate_sha256": digest}
    task = task_manager.create_task(
        "learning.validate_candidate", payload, max_attempts=3
    )
    worker_id = "knowledge-lifecycle-worker"
    claimed = task_manager.claim_next_task(worker_id)
    assert claimed is not None and claimed["id"] == task["id"]
    context = TaskContext(
        task_id=task["id"],
        worker_id=worker_id,
        lease_epoch=claimed["lease_epoch"],
    )
    with task_runtime_database.connection() as connection:
        connection.execute(
            "UPDATE task_queue SET lease_expires_at=? WHERE id=?",
            ("2000-01-01T00:00:00.000000+00:00", task["id"]),
        )
    reclaimed = task_manager.claim_next_task(worker_id)
    assert reclaimed is not None and reclaimed["id"] == task["id"]
    assert reclaimed["lease_epoch"] > context.lease_epoch

    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        knowledge_lifecycle.record_candidate_review(
            candidate_id,
            candidate_sha256=digest,
            review_kind="ai_review",
            verdict="supports",
            reviewer_id="reviewer-one",
            model_id="reviewer-model",
            note="This review note is long enough to pass the required minimum length.",
            input_sha256="a" * 64,
            output_sha256="b" * 64,
            _trusted_adapter=True,
            task_context=context,
            expected_task_type="learning.validate_candidate",
            expected_payload=payload,
        )

    with learning.learning_connection() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM knowledge_candidate_reviews WHERE candidate_id=?",
            (candidate_id,),
        ).fetchone()[0]
    assert count == 0


def test_candidate_readiness_fails_closed_without_evidence(lifecycle_store):
    job = learning.create_job("Lifecycle candidate")
    candidate_id, digest = _candidate(job["id"])

    result = knowledge_lifecycle.candidate_readiness(candidate_id)

    assert result["candidate_sha256"] == digest
    assert result["ready_for_promotion"] is False
    assert result["status"] == "awaiting_evidence"
    assert result["checks"]["two_supporting_source_hosts"] is False
    assert result["checks"]["controlled_test_passed"] is False


def test_source_review_requires_live_content_hash(lifecycle_store, monkeypatch):
    job = learning.create_job("Source review")
    candidate_id, digest = _candidate(job["id"])
    live_text = "Current source content for a candidate review."
    monkeypatch.setattr(
        "app.web_sources.fetch_public_document",
        lambda *args, **kwargs: SimpleNamespace(text=live_text),
    )

    with pytest.raises(ValueError, match="does not match"):
        knowledge_lifecycle.record_candidate_review(
            candidate_id,
            candidate_sha256=digest,
            review_kind="source",
            verdict="supports",
            reviewer_id="source-reviewer",
            note="The source was inspected for direct relevance to this candidate.",
            source_url="https://docs.example.test/topic",
            source_sha256="0" * 64,
        )


def test_source_review_binds_live_hash_and_candidate_hash(lifecycle_store, monkeypatch):
    job = learning.create_job("Bound source review")
    candidate_id, digest = _candidate(job["id"])
    live_text = "Current source content for a candidate review."
    source_digest = hashlib.sha256(live_text.encode("utf-8")).hexdigest()
    monkeypatch.setattr(
        "app.web_sources.fetch_public_document",
        lambda *args, **kwargs: SimpleNamespace(text=live_text),
    )

    saved = knowledge_lifecycle.record_candidate_review(
        candidate_id,
        candidate_sha256=digest,
        review_kind="source",
        verdict="supports",
        reviewer_id="source-reviewer",
        note="The source was inspected for direct relevance to this candidate.",
        source_url="https://docs.example.test/topic",
        source_sha256=source_digest,
    )

    assert saved["candidate_sha256"] == digest
    assert saved["source_sha256"] == source_digest
    assert saved["source_host"] == "docs.example.test"


def test_public_api_cannot_forge_ai_review_evidence(lifecycle_store):
    job = learning.create_job("Reject forged reviewer")
    candidate_id, digest = _candidate(job["id"])

    response = lifecycle_store.post(
        f"/api/learning/candidates/{candidate_id}/evidence",
        json={
            "candidate_sha256": digest,
            "review_kind": "ai_review",
            "verdict": "supports",
            "reviewer_id": "claimed-independent-model",
            "model_id": "claimed-model",
            "input_sha256": "1" * 64,
            "output_sha256": "2" * 64,
            "note": "This public request must not be allowed to forge a model review.",
        },
    )

    assert response.status_code == 422


def test_promotion_refuses_stale_hash_and_keeps_candidate(lifecycle_store):
    job = learning.create_job("Stale candidate")
    candidate_id, digest = _candidate(job["id"])

    with pytest.raises(ValueError, match="not met every"):
        knowledge_lifecycle.promote_candidate(
            candidate_id, expected_candidate_sha256=digest
        )

    with learning.learning_connection() as connection:
        candidate = connection.execute(
            "SELECT promoted_knowledge_id FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
        knowledge = connection.execute(
            "SELECT status FROM knowledge_items WHERE job_id=?", (job["id"],)
        ).fetchone()
    assert candidate["promoted_knowledge_id"] is None
    assert knowledge["status"] == "unverified"


def test_review_schema_is_registered_and_indexed(lifecycle_store):
    with learning.learning_connection() as connection:
        table = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='knowledge_candidate_reviews'"
        ).fetchone()
        index = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name='idx_candidate_reviews_candidate'"
        ).fetchone()
    assert table is not None
    assert index is not None



def test_two_models_and_two_live_sources_allow_audited_promotion(lifecycle_store, monkeypatch):
    job = learning.create_job("Multi-model validation")
    content = "A temporary lesson checked against two independent public sources."
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    urls = ["https://alpha.example.test/guide", "https://beta.other.test/reference"]
    texts = {
        urls[0]: "Alpha source describes the mechanism, expected behavior, constraints, and version scope in detail.",
        urls[1]: "Beta source independently documents the same mechanism, behavior, limitations, and version applicability.",
    }
    with learning.learning_connection() as connection:
        connection.execute(
            """INSERT INTO knowledge_items(topic, content, source_kind, version, status, job_id)
               VALUES (?, ?, ?, ?, 'unverified', ?)""",
            ("Multi-model validation", content, "web_retrieved", 1, job["id"]),
        )
        cursor = connection.execute(
            """INSERT INTO temporary_knowledge_candidates(
                   job_id, topic, content, source_kind, source_urls_json,
                   content_sha256, quality_report_json
               ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (job["id"], "Multi-model validation", content, "web_retrieved",
             json.dumps(urls), digest, json.dumps({"accepted": True})),
        )
        candidate_id = int(cursor.lastrowid)

    monkeypatch.setattr(
        "app.web_sources.fetch_public_document",
        lambda url, *_args, **_kwargs: SimpleNamespace(text=texts[url], title=url),
    )
    monkeypatch.setattr(
        "app.ollama.list_models",
        lambda: [
            {"name": "reviewer-one", "digest": "digest-one"},
            {"name": "reviewer-two", "digest": "digest-two"},
        ],
    )

    def fake_chat(prompt, **kwargs):
        request = json.loads(prompt)
        return json.dumps({
            "verdict": "supports",
            "rationale": "The central lesson claims are supported by both supplied independent sources.",
            "source_verdicts": [
                {
                    "url": source["url"],
                    "verdict": "supports",
                    "rationale": "This source directly supports the candidate's central claim and scope.",
                }
                for source in request["sources"]
            ],
        })

    monkeypatch.setattr("app.ollama.chat", fake_chat)
    monkeypatch.setattr(learning_review_client, "list_reviewers", lambda: _REVIEWERS)
    monkeypatch.setattr(
        learning_review_client, "run_reviewer",
        lambda reviewer, prompt, *, system_prompt: {
            "content": fake_chat(prompt),
            "model": reviewer["model"], "provider_id": "test", "digest": reviewer["digest"],
            "model_id": reviewer["model_id"], "reviewer_id": reviewer["reviewer_id"],
            "usage": None, "system_fingerprint": "test",
        },
    )

    result = knowledge_lifecycle.validate_candidate_with_models(candidate_id)

    assert result["ready_for_promotion"] is True
    assert result["status"] == "ready_for_promotion"
    promoted = knowledge_lifecycle.promote_candidate(
        candidate_id, expected_candidate_sha256=digest
    )
    assert promoted["promoted"] is True
    assert promoted["knowledge"]["status"] == "retained_after_review"
    with learning.learning_connection() as connection:
        candidate = connection.execute(
            "SELECT status, promoted_knowledge_id FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
        reviews = connection.execute(
            "SELECT review_kind, COUNT(*) AS n FROM knowledge_candidate_reviews WHERE candidate_id=? GROUP BY review_kind",
            (candidate_id,),
        ).fetchall()
    assert candidate["status"] == "passed"
    assert candidate["promoted_knowledge_id"] is not None
    counts = {row["review_kind"]: row["n"] for row in reviews}
    assert counts["source"] >= 2
    assert counts["ai_review"] == 2
    assert counts["test_review"] == 1



def test_one_available_reviewer_does_not_reject_or_promote_candidate(lifecycle_store, monkeypatch):
    job = learning.create_job("Insufficient reviewers")
    content = "Temporary lesson that remains in staging when independent review is unavailable."
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    urls = ["https://alpha.example.test/guide", "https://beta.other.test/reference"]
    texts = {
        urls[0]: "Alpha source describes the mechanism, expected behavior, constraints, and version scope in detail.",
        urls[1]: "Beta source independently documents the same mechanism, behavior, limitations, and version applicability.",
    }
    with learning.learning_connection() as connection:
        connection.execute(
            """INSERT INTO knowledge_items(topic, content, source_kind, version, status, job_id)
               VALUES (?, ?, ?, ?, 'unverified', ?)""",
            ("Insufficient reviewers", content, "web_retrieved", 1, job["id"]),
        )
        candidate_id = int(connection.execute(
            """INSERT INTO temporary_knowledge_candidates(
                   job_id, topic, content, source_kind, source_urls_json,
                   content_sha256, quality_report_json
               ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (job["id"], "Insufficient reviewers", content, "web_retrieved",
             json.dumps(urls), digest, json.dumps({"accepted": True})),
        ).lastrowid)
    monkeypatch.setattr(
        "app.web_sources.fetch_public_document",
        lambda url, *_args, **_kwargs: SimpleNamespace(text=texts[url], title=url),
    )
    monkeypatch.setattr(
        "app.ollama.list_models",
        lambda: [{"name": "only-reviewer", "digest": "only-digest"}],
    )

    result = knowledge_lifecycle.validate_candidate_with_models(candidate_id)

    assert result["status"] == "awaiting_evidence"
    assert result["ready_for_promotion"] is False
    with learning.learning_connection() as connection:
        row = connection.execute(
            "SELECT status, promoted_knowledge_id FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
    assert row["status"] == "awaiting_test"
    assert row["promoted_knowledge_id"] is None


def test_rejection_requires_two_models_and_two_live_contradictory_sources(lifecycle_store, monkeypatch):
    source_text = "Original source material must remain auditable after a contradiction decision."
    job = learning.create_job("Repeated contradiction", source_text=source_text)
    content = "Temporary lesson whose central claim may be contradicted by evidence."
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    urls = ["https://alpha.example.test/guide", "https://beta.other.test/reference"]
    texts = {
        urls[0]: "Alpha source explicitly contradicts the claim, including its mechanism and documented constraints.",
        urls[1]: "Beta source explicitly contradicts the claim and documents an incompatible behavior and scope.",
    }
    assessment_json = json.dumps({"previous_assessment": "preserve this diagnostic"})
    test_plan = {"version": 1, "tests": [{"name": "prior test plan"}]}
    test_results = [{"test": "prior test result", "passed": False}]
    with learning.learning_connection() as connection:
        connection.execute(
            "UPDATE learning_jobs SET assessment_json=?, error='prior job failure' WHERE id=?",
            (assessment_json, job["id"]),
        )
        connection.execute(
            """INSERT INTO knowledge_items(topic, content, source_kind, version, status, job_id)
               VALUES (?, ?, ?, ?, 'unverified', ?)""",
            ("Repeated contradiction", content, "web_retrieved", 1, job["id"]),
        )
        candidate_id = int(connection.execute(
            """INSERT INTO temporary_knowledge_candidates(
                   job_id, topic, content, source_kind, source_urls_json,
                   content_sha256, quality_report_json
               ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (job["id"], "Repeated contradiction", content, "web_retrieved",
             json.dumps(urls), digest, json.dumps({"accepted": True})),
        ).lastrowid)
        connection.execute(
            """UPDATE temporary_knowledge_candidates
               SET test_plan_json=?, test_results_json=?, failure_reason='prior candidate failure' WHERE id=?""",
            (json.dumps(test_plan), json.dumps(test_results), candidate_id),
        )
    monkeypatch.setattr(
        "app.web_sources.fetch_public_document",
        lambda url, *_args, **_kwargs: SimpleNamespace(text=texts[url], title=url),
    )
    monkeypatch.setattr(
        "app.ollama.list_models",
        lambda: [
            {"name": "reviewer-one", "digest": "digest-one"},
            {"name": "reviewer-two", "digest": "digest-two"},
        ],
    )

    def contradictory_chat(prompt, **kwargs):
        request = json.loads(prompt)
        return json.dumps({
            "verdict": "contradicts",
            "rationale": "The sources directly contradict the central lesson claim and its stated scope.",
            "source_verdicts": [
                {
                    "url": source["url"],
                    "verdict": "contradicts",
                    "rationale": "This source directly documents behavior incompatible with the candidate claim.",
                }
                for source in request["sources"]
            ],
        })

    monkeypatch.setattr("app.ollama.chat", contradictory_chat)
    monkeypatch.setattr(learning_review_client, "list_reviewers", lambda: _REVIEWERS)
    monkeypatch.setattr(
        learning_review_client, "run_reviewer",
        lambda reviewer, prompt, *, system_prompt: {
            "content": contradictory_chat(prompt),
            "model": reviewer["model"], "provider_id": "test", "digest": reviewer["digest"],
            "model_id": reviewer["model_id"], "reviewer_id": reviewer["reviewer_id"],
            "usage": None, "system_fingerprint": "test",
        },
    )
    result = knowledge_lifecycle.validate_candidate_with_models(candidate_id)

    assert result["status"] == "rejected_after_review"
    with learning.learning_connection() as connection:
        row = connection.execute(
            """SELECT status, content, source_urls_json, quality_report_json,
                      test_plan_json, test_results_json, failure_reason, promoted_knowledge_id
               FROM temporary_knowledge_candidates WHERE id=?""",
            (candidate_id,),
        ).fetchone()
        knowledge = connection.execute(
            "SELECT status, content FROM knowledge_items WHERE job_id=?",
            (job["id"],),
        ).fetchone()
        job_row = connection.execute(
            "SELECT status, assessment_json, error FROM learning_jobs WHERE id=?",
            (job["id"],),
        ).fetchone()
        source_row = connection.execute(
            "SELECT content FROM learning_source_text WHERE job_id=?",
            (job["id"],),
        ).fetchone()

    assert row["status"] == "failed"
    assert row["content"] == content
    assert json.loads(row["source_urls_json"]) == urls
    assert json.loads(row["quality_report_json"]) == {"accepted": True}
    assert json.loads(row["test_plan_json"]) == test_plan
    assert json.loads(row["test_results_json"]) == test_results
    assert "rejected_after_review" in row["failure_reason"]
    assert "prior candidate failure" in row["failure_reason"]
    assert "prior job failure" in job_row["error"]
    assert row["promoted_knowledge_id"] is None
    assert knowledge["status"] == "conflicting"
    assert knowledge["content"] == content
    assert job_row["status"] == "rejected"
    assert job_row["assessment_json"] == assessment_json
    assert source_row["content"] == source_text

    readiness = knowledge_lifecycle.candidate_readiness(candidate_id)
    assert readiness["status"] == "rejected_after_review"
    assert readiness["ready_for_promotion"] is False
    assert readiness["checks"]["content_retained"] is True
    assert readiness["checks"]["promotion_blocked"] is True
    assert readiness["contradictions"]
    assert any(item["source_host"] for item in readiness["contradictions"])

    with pytest.raises(ValueError, match="multi-source"):
        knowledge_lifecycle.promote_candidate(
            candidate_id, expected_candidate_sha256=digest
        )
    with pytest.raises(ValueError, match="new versioned candidate"):
        knowledge_lifecycle.record_candidate_review(
            candidate_id,
            candidate_sha256=digest,
            review_kind="ai_review",
            verdict="inconclusive",
            reviewer_id="reviewer-three",
            model_id="reviewer-three",
            note="A terminal candidate requires a new version before reassessment.",
            input_sha256="0" * 64,
            output_sha256="1" * 64,
            _trusted_adapter=True,
        )

    monkeypatch.setattr(
        "app.web_sources.fetch_public_document",
        lambda *_args, **_kwargs: pytest.fail("terminal rejection must not fetch sources again"),
    )
    with pytest.raises(ValueError, match="new versioned candidate"):
        knowledge_lifecycle.record_candidate_review(
            candidate_id,
            candidate_sha256=digest,
            review_kind="source",
            verdict="inconclusive",
            reviewer_id="source-reviewer",
            note="A terminal candidate requires a new version before reassessment.",
            source_url=urls[0],
            source_sha256="2" * 64,
        )
    monkeypatch.setattr(
        "app.ollama.list_models",
        lambda: pytest.fail("terminal rejection must not invoke models again"),
    )
    repeated = knowledge_lifecycle.validate_candidate_with_models(candidate_id)
    assert repeated["status"] == "rejected_after_review"
    assert repeated["ready_for_promotion"] is False


def test_legacy_scrubbed_rejection_remains_readable_without_fabricating_content(lifecycle_store):
    job = learning.create_job("Legacy scrubbed candidate")
    candidate_id, _digest = _candidate(job["id"])
    with learning.learning_connection() as connection:
        connection.execute(
            """UPDATE temporary_knowledge_candidates
               SET content='', status='failed',
                   failure_reason='rejected_after_review: legacy scrubbed record'
               WHERE id=?""",
            (candidate_id,),
        )

    readiness = knowledge_lifecycle.candidate_readiness(candidate_id)

    assert readiness["status"] == "rejected_after_review"
    assert readiness["ready_for_promotion"] is False
    assert readiness["checks"]["content_retained"] is False
    assert readiness["checks"]["legacy_content_scrubbed"] is True

def test_source_diversity_collapses_subdomains_of_the_same_registrable_domain(lifecycle_store, monkeypatch):
    job = learning.create_job("Subdomain source diversity")
    candidate_id, digest = _candidate(job["id"])
    live_text = "A source page with enough content to bind this exact source hash."
    live_hash = hashlib.sha256(live_text.encode("utf-8")).hexdigest()
    monkeypatch.setattr(
        "app.web_sources.fetch_public_document",
        lambda *args, **kwargs: SimpleNamespace(text=live_text),
    )
    for url in (
        "https://docs.example.test/topic",
        "https://api.example.test/reference",
    ):
        knowledge_lifecycle.record_candidate_review(
            candidate_id,
            candidate_sha256=digest,
            review_kind="source",
            verdict="supports",
            reviewer_id="source-reviewer",
            note="The source was inspected for direct relevance to this candidate.",
            source_url=url,
            source_sha256=live_hash,
        )

    readiness = knowledge_lifecycle.candidate_readiness(candidate_id)
    assert readiness["checks"]["two_supporting_source_hosts"] is False
    assert readiness["checks"]["two_supporting_source_domains"] is False
    assert readiness["evidence_counts"]["supporting_source_hosts"] == 1
    assert readiness["evidence_counts"]["supporting_source_domains"] == 1


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("docs.python.org", "python.org"),
        ("learn.microsoft.com", "microsoft.com"),
        ("api.example.co.uk", "example.co.uk"),
        ("EXAMPLE.TEST.", "example.test"),
    ],
)
def test_registrable_domain_normalization(host, expected):
    assert knowledge_lifecycle._registrable_source_domain(host) == expected


def test_worker_deduplicates_sibling_hosts_before_spending_model_calls(lifecycle_store, monkeypatch):
    job = learning.create_job("Sibling source hosts")
    candidate_id, _digest = _candidate(job["id"])
    urls = [
        "https://docs.example.test/guide",
        "https://api.example.test/reference",
    ]
    with learning.learning_connection() as connection:
        connection.execute(
            "UPDATE temporary_knowledge_candidates SET source_urls_json=? WHERE id=?",
            (json.dumps(urls), candidate_id),
        )
    monkeypatch.setattr(
        "app.web_sources.fetch_public_document",
        lambda url, *_args, **_kwargs: SimpleNamespace(
            text="A sufficiently long page describing the same source organization and its documented behavior.",
            title=url,
        ),
    )
    model_list_called = False

    def list_models():
        nonlocal model_list_called
        model_list_called = True
        return []

    monkeypatch.setattr("app.ollama.list_models", list_models)
    result = knowledge_lifecycle.validate_candidate_with_models(candidate_id)

    assert result["status"] == "awaiting_evidence"
    assert result["ready_for_promotion"] is False
    assert model_list_called is False


def test_legacy_scrubbed_rejection_remains_readable_without_fabricating_content(lifecycle_store):
    job = learning.create_job("Legacy scrubbed candidate")
    candidate_id, _digest = _candidate(job["id"])
    with learning.learning_connection() as connection:
        connection.execute(
            """UPDATE temporary_knowledge_candidates
               SET content='', status='failed',
                   failure_reason='rejected_after_review: legacy scrubbed record'
               WHERE id=?""",
            (candidate_id,),
        )

    readiness = knowledge_lifecycle.candidate_readiness(candidate_id)

    assert readiness["status"] == "rejected_after_review"
    assert readiness["ready_for_promotion"] is False
    assert readiness["checks"]["content_retained"] is False
    assert readiness["checks"]["legacy_content_scrubbed"] is True

def test_terminal_rejection_stops_before_source_fetch_or_model_calls(lifecycle_store, monkeypatch):
    job = learning.create_job("Terminal rejection guard")
    candidate_id, digest = _candidate(job["id"])
    with learning.learning_connection() as connection:
        connection.execute(
            """UPDATE temporary_knowledge_candidates
               SET status='failed',
                   failure_reason='rejected_after_review: terminal evidence conflict; promotion blocked.'
               WHERE id=?""",
            (candidate_id,),
        )

    def unexpected_external_call(*_args, **_kwargs):
        raise AssertionError("terminal candidate must not trigger source or model calls")

    monkeypatch.setattr("app.web_sources.fetch_public_document", unexpected_external_call)
    monkeypatch.setattr("app.ollama.list_models", unexpected_external_call)

    result = knowledge_lifecycle.validate_candidate_with_models(candidate_id)
    assert result["status"] == "rejected_after_review"
    assert result["ready_for_promotion"] is False

    with pytest.raises(ValueError, match="Candidate was rejected after review"):
        knowledge_lifecycle.record_candidate_review(
            candidate_id,
            candidate_sha256=digest,
            review_kind="source",
            verdict="contradicts",
            reviewer_id="source-reviewer",
            note="Terminal candidates cannot accept new evidence or external fetches.",
            source_url="https://docs.example.test/topic",
            source_sha256="1" * 64,
        )
