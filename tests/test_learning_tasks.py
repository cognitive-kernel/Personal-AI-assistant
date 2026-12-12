import pytest

from app import db, learning, learning_tasks, ollama, task_manager, web_sources
from app.learning_tasks import (
    LEARNING_TASK_TYPE,
    cancel_learning_job,
    cancel_learning_task,
    enqueue_learning_task,
    handle_learning_job as _handle_learning_job,
    PermanentLearningTaskError,
    RetryableLearningTaskError,
    reconcile_queued_learning_tasks,
)
from app.task_worker import TaskContext
from app.modules.learning.infrastructure.database import learning_connection as module_learning_connection
from app.modules.task_runtime.database import connection as task_runtime_connection


def handle_learning_job(payload, checkpoint, context):
    return _handle_learning_job(
        payload, checkpoint, context,
        task_runtime=task_manager,
        learning_connection=module_learning_connection,
        ollama_error_type=ollama.OllamaError,
    )


@pytest.fixture
def learning_task_store(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "task-runtime.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "task-runtime.lock"))
    task_manager.initialize_task_store()
    monkeypatch.setattr(
        learning_tasks, "_resolve_task_ports",
        lambda task_runtime=None, learning_connection=None, **ports: (
            task_runtime or ports.get("task_manager") or task_manager,
            learning_connection or module_learning_connection,
        ),
    )
    original_record = learning_tasks._record_learning_escalation
    def record_escalation(*args, **kwargs):
        kwargs.setdefault("task_runtime", task_manager)
        kwargs.setdefault("learning_connection", module_learning_connection)
        return original_record(*args, **kwargs)
    monkeypatch.setattr(learning_tasks, "_record_learning_escalation", record_escalation)


def _claimed_context(job_id):
    task = task_manager.create_task(LEARNING_TASK_TYPE, {"job_id": job_id}, max_attempts=2)
    claimed = task_manager.claim_next_task("worker-1")
    assert claimed["id"] == task["id"]
    return TaskContext(task_id=task["id"], worker_id="worker-1", lease_epoch=claimed["lease_epoch"]), task


def test_stale_learning_task_cannot_claim_domain_job(learning_task_store):
    job = learning.create_job("Stale learning task claim")
    context, task = _claimed_context(job["id"])
    with task_runtime_connection() as connection:
        connection.execute(
            "UPDATE task_queue SET lease_expires_at=? WHERE id=?",
            ("2000-01-01T00:00:00.000000+00:00", task["id"]),
        )
    reclaimed = task_manager.claim_next_task("worker-1")
    assert reclaimed is not None and reclaimed["id"] == task["id"]
    assert reclaimed["lease_epoch"] > context.lease_epoch

    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        learning.run_job(
            job["id"],
            task_context=context,
            expected_task_type=LEARNING_TASK_TYPE,
            expected_payload={"job_id": job["id"]},
        )

    assert learning.get_job(job["id"])["status"] == "queued"


def test_stale_parent_cannot_create_researched_child_job(learning_task_store):
    parent_job = learning.create_job("Parent curriculum task")
    payload = {"job_id": parent_job["id"]}
    parent_task = task_manager.create_task(LEARNING_TASK_TYPE, payload, max_attempts=3)
    claimed = task_manager.claim_next_task("parent-worker")
    assert claimed is not None and claimed["id"] == parent_task["id"]
    context = TaskContext(
        task_id=parent_task["id"],
        worker_id="parent-worker",
        lease_epoch=claimed["lease_epoch"],
    )
    with learning.learning_connection() as connection:
        path_id = int(connection.execute(
            "INSERT INTO learning_paths(curriculum_slug, title) VALUES (?, ?)",
            ("stale-parent-path", "Stale parent path"),
        ).lastrowid)
        topic_id = int(connection.execute(
            "INSERT INTO learning_path_topics(path_id, topic, position) VALUES (?, ?, ?)",
            (path_id, "Child topic", 0),
        ).lastrowid)
    with task_runtime_connection() as connection:
        connection.execute(
            "UPDATE task_queue SET lease_expires_at=? WHERE id=?",
            ("2000-01-01T00:00:00.000000+00:00", parent_task["id"]),
        )
    reclaimed = task_manager.claim_next_task("parent-worker")
    assert reclaimed is not None and reclaimed["id"] == parent_task["id"]
    assert reclaimed["lease_epoch"] > context.lease_epoch

    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        learning.create_job(
            "Child topic",
            path_topic_id=topic_id,
            task_context=context,
            expected_task_type=LEARNING_TASK_TYPE,
            expected_payload=payload,
        )

    with learning.learning_connection() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM learning_jobs WHERE path_topic_id=?",
            (topic_id,),
        ).fetchone()[0]
    assert count == 0


def test_stale_learning_task_cannot_persist_source_discovery_fallback(
    learning_task_store, monkeypatch
):
    job = learning.create_job("Stale source discovery")
    payload = {"job_id": job["id"]}
    task = task_manager.create_task(LEARNING_TASK_TYPE, payload, max_attempts=3)
    worker_id = "source-discovery-worker"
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
    monkeypatch.setattr(web_sources, "discover_sources", lambda *_args, **_kwargs: [])

    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        learning._discover_and_store_sources(
            job["id"], job["topic"], task_context=context,
            expected_task_type=LEARNING_TASK_TYPE,
            expected_payload=payload,
        )

    with learning.learning_connection() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM learning_evidence WHERE job_id=?",
            (job["id"],),
        ).fetchone()[0]
    assert count == 0


def test_stale_task_epoch_cannot_mutate_learning_job_domain_row(learning_task_store):
    job = learning.create_job("Fence stale learning job writer")
    context, task = _claimed_context(job["id"])

    with task_runtime_connection() as conn:
        conn.execute(
            "UPDATE task_queue SET lease_expires_at='2000-01-01T00:00:00.000000+00:00' WHERE id=?",
            (task["id"],),
        )

    reclaimed = task_manager.claim_next_task("worker-1")
    assert reclaimed is not None
    assert reclaimed["id"] == task["id"]
    assert reclaimed["lease_epoch"] > context.lease_epoch

    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        learning.run_job(job["id"], task_context=context, expected_task_type=LEARNING_TASK_TYPE, expected_payload={"job_id": job["id"]})

    saved = learning.get_job(job["id"])
    assert saved["status"] == "queued"
    assert not saved["lesson"]
    with learning.learning_connection() as conn:
        evidence_count = conn.execute(
            "SELECT COUNT(*) FROM learning_evidence WHERE job_id=?", (job["id"],)
        ).fetchone()[0]
    assert evidence_count == 0

def test_stale_task_epoch_cannot_write_learning_escalation(learning_task_store):
    job = learning.create_job("Fence stale learning escalation writer")
    context, task = _claimed_context(job["id"])

    with task_runtime_connection() as conn:
        conn.execute(
            "UPDATE task_queue SET lease_expires_at='2000-01-01T00:00:00.000000+00:00' WHERE id=?",
            (task["id"],),
        )
    reclaimed = task_manager.claim_next_task("worker-1")
    assert reclaimed is not None and reclaimed["lease_epoch"] > context.lease_epoch

    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        learning_tasks._record_learning_escalation(
            task["id"], job["id"], "permanent_failure",
            "Stale worker must not create a human-review escalation.",
            task_context=context,
            expected_task_type=LEARNING_TASK_TYPE,
            expected_payload={"job_id": job["id"]},
        )

    with learning.learning_connection() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM learning_escalations WHERE task_id=?", (task["id"],)
        ).fetchone()[0]
    assert count == 0

def test_lease_reclaimed_during_learning_generation_blocks_failure_settlement(
    learning_task_store, monkeypatch,
):
    job = learning.create_job("Fence learning job after generation lease loss")
    context, task = _claimed_context(job["id"])
    request_calls = {"count": 0}

    monkeypatch.setattr(
        learning,
        "_discover_and_store_sources",
        lambda job_id, topic, *, task_context=None, expected_task_type=None, expected_payload=None: ("Stable source context", "web_search"),
    )

    def reclaim_during_generation(*args, **kwargs):
        request_calls["count"] += 1
        with task_runtime_connection() as conn:
            conn.execute(
                "UPDATE task_queue SET lease_expires_at='2000-01-01T00:00:00.000000+00:00' WHERE id=?",
                (task["id"],),
            )
        reclaimed = task_manager.claim_next_task("worker-1")
        assert reclaimed is not None
        assert reclaimed["lease_epoch"] > context.lease_epoch
        raise RuntimeError("simulated model failure after lease reclamation")

    monkeypatch.setattr(learning, "_request", reclaim_during_generation)

    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        learning.run_job(job["id"], task_context=context, expected_task_type=LEARNING_TASK_TYPE, expected_payload={"job_id": job["id"]})

    assert request_calls["count"] == 1
    saved = learning.get_job(job["id"])
    assert saved["status"] == "running"
    assert not saved["lesson"]
    with task_runtime_connection() as conn:
        current_epoch = conn.execute(
            "SELECT lease_epoch FROM task_queue WHERE id=?", (task["id"],)
        ).fetchone()[0]
    assert current_epoch > context.lease_epoch

def test_learning_task_missing_domain_record_is_permanent(learning_task_store):
    context, _task = _claimed_context(999999)

    with pytest.raises(PermanentLearningTaskError, match="does not exist"):
        handle_learning_job({"job_id": 999999}, None, context)


def test_learning_task_classifies_model_failure_as_retryable(
    learning_task_store, monkeypatch
):
    job = learning.create_job("Retry transient learning failure")

    def fail(_job_id, *, task_context=None, expected_task_type=None, expected_payload=None):
        raise learning.LearningError("temporary failure") from ollama.OllamaError(
            "connection timed out", retryable=True
        )

    monkeypatch.setattr(learning, "run_job", fail)
    context, _task = _claimed_context(job["id"])

    with pytest.raises(RetryableLearningTaskError, match="retry may succeed"):
        handle_learning_job({"job_id": job["id"]}, None, context)


def test_learning_task_handler_persists_real_learning_outcome(
    learning_task_store, monkeypatch
):
    job = learning.create_job("Task handler outcome")

    def fake_run_job(job_id, *, task_context=None, expected_task_type=None, expected_payload=None):
        with learning.learning_connection() as conn:
            conn.execute(
                "UPDATE learning_jobs SET status='completed', updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (job_id,),
            )

    monkeypatch.setattr(learning, "run_job", fake_run_job)
    context, task = _claimed_context(job["id"])

    result = handle_learning_job({"job_id": job["id"]}, None, context)

    assert result == {
        "job_id": job["id"],
        "learning_status": "completed",
        "already_terminal": False,
    }
    assert task_manager.get_task(task["id"])["status"] == "running"
    assert task_manager.get_task(task["id"])["checkpoint"] == {
        "phase": "learning_queued",
        "job_id": job["id"],
    }


@pytest.mark.parametrize("stale_status", ["failed", "running"])
def test_learning_task_handler_recovers_stale_job_for_queue_retry(
    learning_task_store, monkeypatch, stale_status
):
    job = learning.create_job("Retry stale learning")
    with learning.learning_connection() as conn:
        conn.execute(
            "UPDATE learning_jobs SET status=?, error='temporary worker interruption' WHERE id=?",
            (stale_status, job["id"]),
        )

    def fake_run_job(job_id, *, task_context=None, expected_task_type=None, expected_payload=None):
        with learning.learning_connection() as conn:
            conn.execute(
                "UPDATE learning_jobs SET status='running' WHERE id=?", (job_id,)
            )
            row = conn.execute(
                "SELECT status FROM learning_jobs WHERE id=?", (job_id,)
            ).fetchone()
            assert row["status"] == "running"
            conn.execute(
                "UPDATE learning_jobs SET status='completed', error=NULL WHERE id=?",
                (job_id,),
            )

    monkeypatch.setattr(learning, "run_job", fake_run_job)
    context, _task = _claimed_context(job["id"])

    result = handle_learning_job({"job_id": job["id"]}, None, context)

    assert result["learning_status"] == "completed"
    assert learning.get_job(job["id"])["status"] == "completed"


def test_learning_task_handler_does_not_repeat_terminal_job(
    learning_task_store, monkeypatch
):
    job = learning.create_job("Already completed learning")
    with learning.learning_connection() as conn:
        conn.execute(
            "UPDATE learning_jobs SET status='completed' WHERE id=?", (job["id"],)
        )

    def unexpected_run(_job_id, *, task_context=None, expected_task_type=None, expected_payload=None):
        raise AssertionError("Terminal learning jobs must not run again")

    monkeypatch.setattr(learning, "run_job", unexpected_run)
    context, _task = _claimed_context(job["id"])

    result = handle_learning_job({"job_id": job["id"]}, None, context)

    assert result["already_terminal"] is True
    assert result["learning_status"] == "completed"


@pytest.mark.parametrize("payload", [{}, {"job_id": True}, {"job_id": 0}, {"job_id": "3"}])
def test_learning_task_handler_rejects_invalid_job_ids(
    learning_task_store, payload
):
    job = learning.create_job("Invalid task payload")
    context, _task = _claimed_context(job["id"])
    with pytest.raises(PermanentLearningTaskError, match="positive integer job_id"):
        handle_learning_job(payload, None, context)



def test_learning_enqueue_is_idempotent_and_payload_contains_only_job_id(learning_task_store):
    job = learning.create_job("Durable enqueue")
    first = enqueue_learning_task(job["id"])
    second = enqueue_learning_task(job["id"])

    assert first["id"] == second["id"]
    assert first["task_type"] == LEARNING_TASK_TYPE
    assert first["payload"] == {"job_id": job["id"]}
    assert first["dedupe_key"] == f"learning-job:{job['id']}"


def test_reconciliation_creates_missing_task_for_queued_job(learning_task_store):
    job = learning.create_job("Recover orphan queued job")

    assert reconcile_queued_learning_tasks() == 1
    tasks = task_manager.list_tasks()
    matching = [item for item in tasks if item["payload"] == {"job_id": job["id"]}]

    assert len(matching) == 1
    assert matching[0]["task_type"] == LEARNING_TASK_TYPE


def test_reconciliation_does_not_duplicate_existing_task(learning_task_store):
    job = learning.create_job("Already enqueued job")
    existing = enqueue_learning_task(job["id"])

    reconcile_queued_learning_tasks()
    matching = [
        item for item in task_manager.list_tasks()
        if item["payload"] == {"job_id": job["id"]}
    ]

    assert len(matching) == 1
    assert matching[0]["id"] == existing["id"]



def test_reconciliation_continues_after_one_job_enqueue_failure(
    learning_task_store, monkeypatch
):
    first = learning.create_job("First job has a transient enqueue failure")
    second = learning.create_job("Second job must not be starved")
    original_enqueue = enqueue_learning_task
    attempted = []

    def fail_first_job(job_id, *, priority=0, **kwargs):
        attempted.append(job_id)
        if job_id == first["id"]:
            raise RuntimeError("injected transient enqueue failure")
        return original_enqueue(job_id, priority=priority, **kwargs)

    monkeypatch.setattr("app.learning_tasks.enqueue_learning_task", fail_first_job)

    # The first failure is isolated; later jobs are still reconciled.
    assert reconcile_queued_learning_tasks() == 1
    assert attempted == [first["id"], second["id"]]
    assert task_manager.get_task_by_dedupe_key(f"learning-job:{first['id']}") is None
    second_task = task_manager.get_task_by_dedupe_key(f"learning-job:{second['id']}")
    assert second_task is not None

    # A later cycle retries the failed record and leaves the successful task idempotent.
    monkeypatch.setattr("app.learning_tasks.enqueue_learning_task", original_enqueue)
    assert reconcile_queued_learning_tasks() == 2
    first_task = task_manager.get_task_by_dedupe_key(f"learning-job:{first['id']}")
    assert first_task is not None
    assert task_manager.get_task_by_dedupe_key(f"learning-job:{second['id']}")["id"] == second_task["id"]


def test_stopping_queued_learning_cancels_its_queue_task(learning_task_store):
    job = learning.create_job("Cancel queued learning")
    task = enqueue_learning_task(job["id"])

    cancelled = cancel_learning_task(job["id"])

    assert cancelled["id"] == task["id"]
    assert cancelled["status"] == "cancelled"


def test_stopping_running_learning_requests_cooperative_task_cancel(learning_task_store):
    job = learning.create_job("Cancel running learning")
    task = enqueue_learning_task(job["id"])
    claimed = task_manager.claim_next_task("worker-cancel")
    assert claimed["id"] == task["id"]

    cancelled = cancel_learning_task(job["id"])

    assert cancelled["id"] == task["id"]
    assert cancelled["status"] == "cancel_requested"


def test_cancel_learning_task_is_safe_when_no_queue_task_exists(learning_task_store):
    job = learning.create_job("No queue task yet")

    assert cancel_learning_task(job["id"]) is None


def test_cancel_learning_job_cancels_active_recovery_task(learning_task_store):
    job = learning.create_job("Cancel recovery task")
    original = enqueue_learning_task(job["id"])
    recovery = task_manager.create_task(
        LEARNING_TASK_TYPE,
        {"job_id": job["id"]},
        max_attempts=3,
        dedupe_key=f"learning-job:{job['id']}:recovery:1",
    )
    with task_runtime_connection() as conn:
        conn.execute(
            "UPDATE task_queue SET status='failed', error='original exhausted' WHERE id=?",
            (original["id"],),
        )

    claimed = task_manager.claim_next_task("recovery-worker")
    assert claimed["id"] == recovery["id"]
    cancelled = cancel_learning_job(job["id"])

    assert cancelled is not None
    assert cancelled["id"] == recovery["id"]
    assert cancelled["status"] == "cancel_requested"
    assert learning.get_job(job["id"])["status"] == "cancelled"


def test_worker_recovers_when_lesson_commit_precedes_task_completion(
    learning_task_store, monkeypatch
):
    """A crash in the lesson/task dual-write window must not generate a duplicate lesson."""
    from app.task_worker import TaskWorker

    job = learning.create_job("Crash window recovery")
    task = enqueue_learning_task(job["id"])
    generation_calls = []

    def persist_completed_lesson(job_id, *, task_context=None, expected_task_type=None, expected_payload=None):
        generation_calls.append(job_id)
        with learning.learning_connection() as conn:
            conn.execute(
                """UPDATE learning_jobs
                   SET status='completed', lesson='persisted lesson',
                       assessment_json='{"questions":[],"answer_key":[],"learning_outcomes":[]}',
                       quality_json='{"accepted":true,"score":90}',
                       error=NULL, updated_at=CURRENT_TIMESTAMP
                   WHERE id=?""",
                (job_id,),
            )

    monkeypatch.setattr(learning, "run_job", persist_completed_lesson)
    original_complete = task_manager.complete_task
    complete_calls = {"count": 0}

    def fail_once_after_domain_commit(task_id, worker_id, result, *, lease_epoch):
        complete_calls["count"] += 1
        if complete_calls["count"] == 1:
            raise RetryableTaskError("injected crash after lesson commit")
        return original_complete(task_id, worker_id, result, lease_epoch=lease_epoch)

    monkeypatch.setattr(task_manager, "complete_task", fail_once_after_domain_commit)
    worker = TaskWorker(
        "learning-recovery-worker",
        {LEARNING_TASK_TYPE: handle_learning_job},
        lease_seconds=30,
    )

    assert worker.run_once() is True
    after_interruption = task_manager.get_task(task["id"])
    assert after_interruption["status"] == "queued"
    assert learning.get_job(job["id"])["status"] == "completed"
    assert learning.get_job(job["id"])["lesson"] == "persisted lesson"
    assert generation_calls == [job["id"]]

    # Make the bounded retry immediately eligible without sleeping in the test.
    with task_runtime_connection() as conn:
        conn.execute(
            "UPDATE task_queue SET scheduled_at='2000-01-01T00:00:00.000000+00:00' WHERE id=?",
            (task["id"],),
        )

    assert worker.run_once() is True
    recovered = task_manager.get_task(task["id"])
    assert recovered["status"] == "succeeded"
    assert recovered["result"] == {
        "job_id": job["id"],
        "learning_status": "completed",
        "already_terminal": True,
    }
    assert generation_calls == [job["id"]]
    assert learning.get_job(job["id"])["lesson"] == "persisted lesson"



def test_reconciliation_creates_one_bounded_recovery_for_failed_queue_task(
    learning_task_store,
):
    job = learning.create_job("Orphaned learning after terminal queue failure")
    original = enqueue_learning_task(job["id"])
    with task_runtime_connection() as conn:
        conn.execute(
            "UPDATE task_queue SET status='failed', error='worker exhausted' WHERE id=?",
            (original["id"],),
        )
    with learning.learning_connection() as conn:
        conn.execute(
            "UPDATE learning_jobs SET status='queued', error=NULL WHERE id=?",
            (job["id"],),
        )

    assert reconcile_queued_learning_tasks() == 1
    recovery_key = f"learning-job:{job['id']}:recovery:1"
    recovery = task_manager.get_task_by_dedupe_key(recovery_key)
    assert recovery is not None
    assert recovery["id"] != original["id"]
    assert recovery["status"] == "queued"
    assert task_manager.get_task(original["id"])["status"] == "failed"

    # Reconciliation is idempotent and cannot create a chain of duplicate tasks.
    assert reconcile_queued_learning_tasks() == 1
    assert task_manager.get_task_by_dedupe_key(recovery_key)["id"] == recovery["id"]
    assert len([
        item for item in task_manager.list_tasks(limit=100)
        if item["payload"] == {"job_id": job["id"]}
    ]) == 2


def test_reconciliation_escalates_instead_of_looping_after_recovery_exhaustion(
    learning_task_store,
):
    from app.learning_tasks import list_learning_escalations

    job = learning.create_job("Learning recovery budget exhausted")
    original = enqueue_learning_task(job["id"])
    recovery = task_manager.create_task(
        LEARNING_TASK_TYPE,
        {"job_id": job["id"]},
        max_attempts=3,
        dedupe_key=f"learning-job:{job['id']}:recovery:1",
    )
    with task_runtime_connection() as conn:
        conn.execute(
            "UPDATE task_queue SET status='failed', error='original exhausted' WHERE id=?",
            (original["id"],),
        )
        conn.execute(
            "UPDATE task_queue SET status='failed', error='recovery exhausted' WHERE id=?",
            (recovery["id"],),
        )
    with learning.learning_connection() as conn:
        conn.execute(
            "UPDATE learning_jobs SET status='queued', error=NULL WHERE id=?",
            (job["id"],),
        )

    assert reconcile_queued_learning_tasks() == 1
    saved_job = learning.get_job(job["id"])
    assert saved_job["status"] == "failed"
    assert "recovery exhausted" in saved_job["error"].lower()
    escalations = list_learning_escalations()
    matching = [item for item in escalations if item["job_id"] == job["id"]]
    assert len(matching) == 1
    assert matching[0]["reason"] == "attempts_exhausted"
    assert matching[0]["task_id"] == recovery["id"]

    # Further startup reconciliation does not create another recovery generation.
    assert reconcile_queued_learning_tasks() == 0
    matching_tasks = [
        item for item in task_manager.list_tasks(limit=100)
        if item["task_type"] == LEARNING_TASK_TYPE
        and item["payload"] == {"job_id": job["id"]}
    ]
    assert len(matching_tasks) == 2
