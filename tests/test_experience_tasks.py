
from app.modules.task_runtime.database import connection as task_runtime_connection
import pytest

from app import db, experience, experience_tasks, sandbox_tasks, task_manager
from app.task_worker import TaskContext
from app.sandbox import SandboxResult
from types import SimpleNamespace


@pytest.fixture(autouse=True)
def isolated_experience_store(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.db"))


class FakeContext:
    def __init__(self):
        self.task_id = 501
        self.checkpoints = []
        self.status = "running"

    def checkpoint(self, value):
        self.checkpoints.append(value)
        return {"status": "running", "checkpoint": value}

    def control_status(self):
        return self.status

    def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
        return None


def _configure(monkeypatch, tmp_path):
    executable = tmp_path / "docker"
    executable.write_text("test executable", encoding="utf-8")
    monkeypatch.setenv("SANDBOX_ENABLED", "true")
    monkeypatch.setenv("SANDBOX_DOCKER_EXECUTABLE", str(executable))
    monkeypatch.setenv("SANDBOX_PYTHON_IMAGE", "python:3.12-slim@sha256:" + "a" * 64)
    monkeypatch.setattr(sandbox_tasks.sandbox_consent, "is_enabled", lambda: True)


def _experience(status="identified"):
    return {
        "id": 17,
        "topic": "Python",
        "problem": "An empty input should produce an empty result.",
        "hypothesis": "The empty-input branch is missing.",
        "status": status,
        "version": 1,
        "source_evidence": [{"url": "https://docs.python.org/3/library/", "claim": "Documented behavior", "excerpt": "Documented behavior"}],
        "test_plan": [{"test": "empty input regression"}],
        "test_results": [],
        "takeaway": "",
    }


def test_stale_experience_task_cannot_persist_test_result(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    task_manager.initialize_task_store()
    item = experience.create_experience(
        "Stale experience test",
        "A stale task must not alter versioned experience evidence.",
        "The controlled test result is written only by the current task owner.",
    )
    item = experience.update_experience(
        item["id"],
        source_evidence=[{
            "url": "https://docs.python.org/3/library/",
            "claim": "Documented Python behavior",
            "excerpt": "Documented behavior",
        }],
        test_plan=[{"test": "lease-fenced test"}],
        test_results=[],
    )
    payload = {
        "experience_id": item["id"],
        "test_name": "lease-fenced test",
        "source_code": "assert True",
        "timeout_seconds": 5,
        "max_output_bytes": 1024,
    }
    task = task_manager.create_task(
        experience_tasks.EXPERIENCE_TEST_TASK_TYPE, payload, max_attempts=3
    )
    worker_id = "experience-test-worker"
    claimed = task_manager.claim_next_task(worker_id)
    assert claimed is not None and claimed["id"] == task["id"]
    context = TaskContext(
        task_id=task["id"],
        worker_id=worker_id,
        lease_epoch=claimed["lease_epoch"],
    )

    def sandbox_handler(_payload, _checkpoint, worker_context):
        with task_runtime_connection() as connection:
            connection.execute(
                "UPDATE task_queue SET lease_expires_at=? WHERE id=?",
                ("2000-01-01T00:00:00.000000+00:00", task["id"]),
            )
        reclaimed = task_manager.claim_next_task(worker_id)
        assert reclaimed is not None and reclaimed["id"] == task["id"]
        assert reclaimed["lease_epoch"] > worker_context.lease_epoch
        # Exercise the transaction-level guard rather than relying only on the
        # cooperative status check immediately before persistence.
        worker_context.control_status = lambda: "running"
        return {
            "execution_status": "succeeded",
            "exit_code": 0,
            "stdout": "assertion passed",
            "stderr": "",
            "source_sha256": "a" * 64,
            "duration_ms": 1,
            "image": "python:test",
        }

    monkeypatch.setattr(experience_tasks.sandbox_client, "is_configured", lambda: True)
    monkeypatch.setattr(experience_tasks.sandbox_client, "is_enabled", lambda: True)
    monkeypatch.setattr(
        experience_tasks.sandbox_client,
        "run_test_harness",
        lambda _source, **kwargs: sandbox_handler(payload, None, kwargs["task_context"]),
    )
    monkeypatch.setattr(
        experience_tasks, "_verify_live_source_evidence",
        lambda value: [
            {
                **evidence,
                "live_content_sha256": "c" * 64,
                "excerpt_sha256": "d" * 64,
            }
            for evidence in value["source_evidence"]
        ],
    )
    handler = experience_tasks.handler_from_environment()
    assert handler is not None

    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        handler(payload, None, context)

    saved = experience.get_experience(item["id"])
    assert saved["version"] == item["version"]
    assert saved["status"] == "identified"
    assert saved["test_results"] == []


def test_runner_requires_configured_sandbox_and_assertion(monkeypatch):
    monkeypatch.delenv("SANDBOX_ENABLED", raising=False)
    monkeypatch.delenv("SANDBOX_DOCKER_EXECUTABLE", raising=False)
    monkeypatch.delenv("SANDBOX_PYTHON_IMAGE", raising=False)
    assert experience_tasks.handler_from_environment() is None
    with pytest.raises(ValueError, match="assert statement"):
        experience_tasks.validate_test_harness("print('looks good')")


def test_controlled_runner_records_real_sandbox_success_and_verifies_only_with_evidence(
    monkeypatch, tmp_path
):
    _configure(monkeypatch, tmp_path)
    monkeypatch.setattr(experience_tasks.experience, "get_experience", lambda _id: _experience())
    monkeypatch.setattr(experience_tasks.web_sources, "fetch_public_document", lambda *args, **kwargs: SimpleNamespace(text="Documented behavior"))
    captured = {}

    def fake_update(experience_id, **changes):
        captured.update(experience_id=experience_id, **changes)
        return {"id": experience_id, "version": 2, **changes}

    monkeypatch.setattr(experience_tasks.experience, "update_experience", fake_update)
    monkeypatch.setattr(
        experience_tasks.sandbox_client,
        "run_test_harness",
        lambda _source, **_kwargs: {
            "execution_status": "succeeded",
            "exit_code": 0,
            "stdout": "assertion passed\\n",
            "stderr": "",
            "duration_ms": 12,
            "source_sha256": "a" * 64,
            "image": "python:3.12-slim",
        },
    )

    handler = experience_tasks.handler_from_environment()
    assert handler is not None
    result = handler(
        {
            "experience_id": 17,
            "test_name": "empty input regression",
            "source_code": "assert [] == list()",
            "timeout_seconds": 5,
            "max_output_bytes": 1024,
        },
        None,
        FakeContext(),
    )

    assert result["passed"] is True
    assert result["experience_status"] == "verified"
    assert captured["status"] == "verified"
    assert captured["_controlled_run"] is True
    assert captured["test_results"][-1]["passed"] is True
    assert captured["test_results"][-1]["runner"] == "docker-sandbox"
    assert captured["test_results"][-1]["source_sha256"]
    assert "source_code" not in captured["test_results"][-1]


def test_controlled_runner_records_failure_without_verification(monkeypatch, tmp_path):
    _configure(monkeypatch, tmp_path)
    monkeypatch.setattr(experience_tasks.experience, "get_experience", lambda _id: _experience())
    monkeypatch.setattr(experience_tasks.web_sources, "fetch_public_document", lambda *args, **kwargs: SimpleNamespace(text="Documented behavior"))
    captured = {}

    def fake_update(experience_id, **changes):
        captured.update(experience_id=experience_id, **changes)
        return {"id": experience_id, "version": 2, **changes}

    monkeypatch.setattr(experience_tasks.experience, "update_experience", fake_update)
    monkeypatch.setattr(
        sandbox_tasks.sandbox,
        "run_python",
        lambda _source, **_kwargs: SandboxResult("failed", 1, "", "AssertionError", 9),
    )

    result = experience_tasks.handler_from_environment()(
        {
            "experience_id": 17,
            "test_name": "empty input regression",
            "source_code": "assert 1 == 2",
        },
        None,
        FakeContext(),
    )

    assert result["passed"] is False
    assert result["experience_status"] == "failed"
    assert captured["status"] == "failed"
    assert captured["test_results"][-1]["passed"] is False


@pytest.mark.parametrize(
    "item,test_name",
    [
        (_experience(status="verified"), "empty input regression"),
        ({**_experience(), "source_evidence": []}, "empty input regression"),
        ({**_experience(), "test_plan": []}, "empty input regression"),
        (_experience(), "different test"),
    ],
)
def test_runner_rejects_unverifiable_or_unplanned_tests(monkeypatch, tmp_path, item, test_name):
    _configure(monkeypatch, tmp_path)
    monkeypatch.setattr(experience_tasks.experience, "get_experience", lambda _id: item)
    handler = experience_tasks.handler_from_environment()
    with pytest.raises(ValueError):
        handler(
            {"experience_id": 17, "test_name": test_name, "source_code": "assert True"},
            None,
            FakeContext(),
        )
