
from app.modules.task_runtime.database import connection as task_runtime_connection
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from app import db, experience, learning_candidate_channels as channels, learning, learning_candidate_experiences as experiences, learning_review_channels as review_channels, task_manager
from app.modules.learning.infrastructure.database import connection as learning_module_connection
from app.modules.experience.application import service as experience_service
from app.modules.learning.infrastructure import experience_client
from app.task_worker import TaskContext


@pytest.fixture
def candidate_store(tmp_path, monkeypatch):
    def persist_locally_for_test(**kwargs):
        contract = kwargs.pop("task_contract")
        context = TaskContext(
            task_id=contract["task_id"], worker_id=contract["worker_id"],
            lease_epoch=contract["lease_epoch"], queue_api=task_manager,
        ) if contract else None
        record, created = experience_service.create_failure_warning_if_missing(
            kwargs.pop("topic"), kwargs.pop("problem"), kwargs.pop("hypothesis"),
            test_plan=kwargs.pop("test_plan"), test_results=kwargs.pop("test_results"),
            takeaway=kwargs.pop("takeaway"),
            related_knowledge_id=kwargs.pop("related_knowledge_id"),
            related_consensus_id=kwargs.pop("related_consensus_id"),
            task_context=context,
            expected_task_type=contract["expected_task_type"] if contract else None,
            expected_payload=contract["expected_payload"] if contract else None,
        )
        return {"experience_id": int(record["id"]), "created": created,
                "failure_sha256": kwargs.pop("failure_sha256")}
    monkeypatch.setattr(experience_client, "record_failure_warning", persist_locally_for_test)
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.db"))
    db.init_databases()
    job = learning.create_job("Channel ledger candidate", source_text="Reference text for the candidate.")
    content = "A staged lesson whose channel results must remain auditable."
    with learning_module_connection() as connection:
        cursor = connection.execute(
            """INSERT INTO temporary_knowledge_candidates(
                   job_id, topic, content, source_kind, source_urls_json,
                   content_sha256, quality_report_json
               ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                job["id"], "Channel ledger candidate", content, "user_provided_text",
                json.dumps(["https://docs.python.org/3/"]),
                hashlib.sha256(content.encode("utf-8")).hexdigest(),
                json.dumps({"accepted": True, "score": 90}),
            ),
        )
        candidate_id = int(cursor.lastrowid)
    return candidate_id


def _stale_review_context(candidate_id):
    payload = {
        "candidate_id": candidate_id,
        "query": "review candidate evidence",
        "web_mode": "search",
    }
    task = task_manager.create_task(
        "learning.review_candidate", payload, max_attempts=3
    )
    worker_id = "candidate-channel-worker"
    claimed = task_manager.claim_next_task(worker_id)
    assert claimed is not None and claimed["id"] == task["id"]
    context = TaskContext(
        task_id=task["id"],
        worker_id=worker_id,
        lease_epoch=claimed["lease_epoch"],
    )
    with task_runtime_connection() as connection:
        connection.execute(
            "UPDATE task_queue SET lease_expires_at=? WHERE id=?",
            ("2000-01-01T00:00:00.000000+00:00", task["id"]),
        )
    reclaimed = task_manager.claim_next_task(worker_id)
    assert reclaimed is not None and reclaimed["id"] == task["id"]
    assert reclaimed["lease_epoch"] > context.lease_epoch
    return context, payload


def test_stale_task_lease_cannot_reserve_candidate_channel(candidate_store):
    context, payload = _stale_review_context(candidate_store)

    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        channels.reserve_channel_run(
            candidate_store, "research_web", "stale-reservation",
            reclaim_running=True, task_context=context,
            expected_task_type="learning.review_candidate",
            expected_payload=payload,
        )

    assert channels.list_candidate_channel_runs(candidate_store) == []


def test_stale_task_lease_cannot_finish_candidate_channel(candidate_store):
    run = channels.reserve_channel_run(candidate_store, "peer_ai", "stale-finish")
    context, payload = _stale_review_context(candidate_store)

    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        channels.finish_channel_run(
            run["id"], "succeeded", result={"reviewed": True},
            attempt_generation=run["attempt_generation"],
            task_context=context,
            expected_task_type="learning.review_candidate",
            expected_payload=payload,
        )

    saved = channels.list_candidate_channel_runs(candidate_store)
    assert len(saved) == 1
    assert saved[0]["status"] == "running"
    assert saved[0]["result"] == {}


def _stale_sandbox_context(candidate_id, content_sha256):
    payload = {
        "candidate_id": candidate_id,
        "content_sha256": content_sha256,
        "test_plan_sha256": "b" * 64,
        "request_id": "sandbox-request-1",
    }
    task = task_manager.create_task(
        "learning.sandbox_candidate", payload, max_attempts=3
    )
    worker_id = "candidate-sandbox-worker"
    claimed = task_manager.claim_next_task(worker_id)
    assert claimed is not None and claimed["id"] == task["id"]
    context = TaskContext(
        task_id=task["id"],
        worker_id=worker_id,
        lease_epoch=claimed["lease_epoch"],
    )
    with task_runtime_connection() as connection:
        connection.execute(
            "UPDATE task_queue SET lease_expires_at=? WHERE id=?",
            ("2000-01-01T00:00:00.000000+00:00", task["id"]),
        )
    reclaimed = task_manager.claim_next_task(worker_id)
    assert reclaimed is not None and reclaimed["id"] == task["id"]
    assert reclaimed["lease_epoch"] > context.lease_epoch
    return context, payload


def test_stale_review_task_cannot_write_channel_failure_experience(candidate_store):
    context, payload = _stale_review_context(candidate_store)
    with learning_module_connection() as connection:
        row = connection.execute(
            "SELECT content_sha256 FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_store,),
        ).fetchone()
    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        experiences.record_candidate_channel_failure(
            candidate_store, topic="Channel ledger candidate",
            content_sha256=row["content_sha256"], channel="peer_ai",
            status="failed", task_context=context,
            expected_task_type="learning.review_candidate",
            expected_payload=payload,
        )
    count = len(experience.list_experiences(
        topic="peer-AI review failure: Channel ledger candidate",
        status="failed", limit=20,
    ))
    assert count == 0


def test_stale_sandbox_task_cannot_write_test_failure_experience(candidate_store):
    with learning_module_connection() as connection:
        row = connection.execute(
            "SELECT content_sha256 FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_store,),
        ).fetchone()
    context, payload = _stale_sandbox_context(candidate_store, row["content_sha256"])
    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        experiences.record_candidate_test_failure(
            candidate_store, topic="Channel ledger candidate",
            content_sha256=row["content_sha256"], test_plan_sha256="b" * 64,
            outcomes=[{"test": "reviewed_test", "passed": False, "status": "failed"}],
            task_context=context, expected_task_type="learning.sandbox_candidate",
            expected_payload=payload,
        )
    count = len(experience.list_experiences(
        topic="Test failure: Channel ledger candidate", status="failed", limit=20,
    ))
    assert count == 0


def test_stale_review_task_cannot_write_review_attempt(candidate_store):
    context, payload = _stale_review_context(candidate_store)
    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        review_channels.record_review_attempt(
            candidate_store, channel="peer_ai", status="failed",
            details={"error_type": "provider_unavailable"},
            task_context=context, expected_task_type="learning.review_candidate",
            expected_payload=payload,
        )
    with learning_module_connection() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM knowledge_review_attempts WHERE candidate_id=?",
            (candidate_store,),
        ).fetchone()[0]
    assert count == 0


def test_stale_review_task_cannot_write_review_evidence(candidate_store):
    context, payload = _stale_review_context(candidate_store)
    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        review_channels.record_review_evidence(
            candidate_store, evidence_kind="context",
            source_url="https://docs.example.test/evidence",
            excerpt="A bounded source excerpt that must not be persisted by a stale task.",
            task_context=context, expected_task_type="learning.review_candidate",
            expected_payload=payload,
        )
    with learning_module_connection() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM knowledge_review_evidence WHERE candidate_id=?",
            (candidate_store,),
        ).fetchone()[0]
    assert count == 0


def test_stale_review_task_cannot_write_peer_consultation(candidate_store):
    context, payload = _stale_review_context(candidate_store)
    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        review_channels.record_peer_consultation(
            candidate_store, provider="peer-one", prompt="Review this candidate.",
            response="This is a bounded peer response that should not be persisted.",
            task_context=context, expected_task_type="learning.review_candidate",
            expected_payload=payload,
        )
    with learning_module_connection() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM knowledge_peer_consultations WHERE candidate_id=?",
            (candidate_store,),
        ).fetchone()[0]
    assert count == 0


def test_channel_run_reservation_is_idempotent_and_does_not_promote(candidate_store):
    first = channels.reserve_channel_run(candidate_store, "research_web", "research-v1")
    second = channels.reserve_channel_run(candidate_store, "research_web", "research-v1")

    assert first["should_execute"] is True
    assert second["should_execute"] is False
    assert first["id"] == second["id"]
    assert first["status"] == "running"

    with learning_module_connection() as connection:
        candidate = connection.execute(
            "SELECT status, promoted_knowledge_id FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_store,),
        ).fetchone()
        runs = connection.execute(
            "SELECT COUNT(*) FROM learning_candidate_channel_runs WHERE candidate_id=?",
            (candidate_store,),
        ).fetchone()[0]
    assert candidate["status"] == "awaiting_test"
    assert candidate["promoted_knowledge_id"] is None
    assert runs == 1


def test_channel_run_terminal_result_is_immutable_and_completion_is_idempotent(candidate_store):
    run = channels.reserve_channel_run(candidate_store, "peer_ai", "peer-v1")
    result = {"provider_count": 2, "responses_hashed": True}
    finished = channels.finish_channel_run(run["id"], "succeeded", result=result)
    repeated = channels.finish_channel_run(run["id"], "succeeded", result=result)

    assert finished["status"] == "succeeded"
    assert finished["result"] == result
    assert finished["result_sha256"] == repeated["result_sha256"]
    assert repeated["finished_at"] == finished["finished_at"]
    assert repeated["should_execute"] is False

    with pytest.raises(channels.CandidateChannelError, match="terminal channel result is immutable"):
        channels.finish_channel_run(run["id"], "failed", result={"reason": "different"})


def test_channel_run_blocks_modified_candidate_content(candidate_store):
    with learning_module_connection() as connection:
        connection.execute(
            "UPDATE temporary_knowledge_candidates SET content='tampered' WHERE id=?",
            (candidate_store,),
        )
    with pytest.raises(channels.CandidateChannelError, match="content hash mismatch"):
        channels.reserve_channel_run(candidate_store, "sandbox", "sandbox-v1")


def test_concurrent_channel_reservation_allows_only_one_executor(candidate_store):
    def reserve(_):
        return channels.reserve_channel_run(candidate_store, "research_web", "same-key")

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = list(pool.map(reserve, range(2)))

    assert first["id"] == second["id"]
    assert sorted([first["should_execute"], second["should_execute"]]) == [False, True]
    history = channels.list_candidate_channel_runs(candidate_store)
    assert len(history) == 1
    assert history[0]["channel"] == "research_web"


@pytest.mark.parametrize("channel", ["research_web", "peer_ai", "sandbox"])
def test_channel_run_result_size_and_status_are_validated(candidate_store, channel):
    run = channels.reserve_channel_run(candidate_store, channel, f"key-{channel}")
    with pytest.raises(channels.CandidateChannelError, match="may finish only"):
        channels.finish_channel_run(run["id"], "running")
    with pytest.raises(channels.CandidateChannelError, match="16 KiB"):
        channels.finish_channel_run(run["id"], "succeeded", result={"payload": "x" * 17000})


def test_channel_reservation_rejects_invalid_keys_channels_and_missing_candidates(candidate_store):
    with pytest.raises(channels.CandidateChannelError, match="Idempotency key"):
        channels.reserve_channel_run(candidate_store, "research_web", "   ")
    with pytest.raises(channels.CandidateChannelError, match="Unsupported"):
        channels.reserve_channel_run(candidate_store, "unknown", "valid-key")
    with pytest.raises(channels.CandidateChannelError, match="does not exist"):
        channels.reserve_channel_run(999999, "research_web", "valid-key")


def test_duplicate_reservation_remains_idempotent_after_candidate_status_changes(candidate_store):
    first = channels.reserve_channel_run(candidate_store, "research_web", "stable-key")
    with learning_module_connection() as connection:
        connection.execute(
            "UPDATE temporary_knowledge_candidates SET status='passed' WHERE id=?",
            (candidate_store,),
        )

    repeated = channels.reserve_channel_run(candidate_store, "research_web", "stable-key")
    assert repeated["id"] == first["id"]
    assert repeated["should_execute"] is False
    assert repeated["status"] == "running"

    with pytest.raises(channels.CandidateChannelError, match="awaiting independent tests"):
        channels.reserve_channel_run(candidate_store, "research_web", "new-key")
