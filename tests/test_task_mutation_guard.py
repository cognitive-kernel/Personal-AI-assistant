from contextlib import contextmanager

from app import db
from app.task_worker import TaskContext


def test_task_context_mutation_guard_holds_ownership_assertion_for_full_scope(monkeypatch):
    calls = []
    executed = []

    class Connection:
        def execute(self, statement):
            executed.append(statement)

    @contextmanager
    def fake_connection():
        yield Connection()

    def fake_assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
        calls.append((connection, expected_task_type, expected_payload))

    monkeypatch.setattr(db, "learning_connection", fake_connection)
    monkeypatch.setattr(TaskContext, "assert_current", fake_assert_current)

    context = TaskContext(task_id=17, worker_id="worker-1", lease_epoch=4)
    payload = {"query": "portable"}

    with context.mutation_guard(
        expected_task_type="research",
        expected_payload=payload,
    ) as assert_current:
        assert_current()

    assert executed == ["BEGIN IMMEDIATE"]
    assert len(calls) == 3
    assert all(call[1:] == ("research", payload) for call in calls)
    assert all(call[0] is not None for call in calls)
