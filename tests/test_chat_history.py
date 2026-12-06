import pytest

from app import chat_history, db, task_manager
from app.modules.chat import storage as chat_storage
from app.task_worker import TaskContext
from app.modules.task_runtime.database import connection as task_runtime_connection


def _configure_databases(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    monkeypatch.setattr(db.defaults, "cloud_resources_db_path", str(tmp_path / "cloud_resources.db"))
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(tmp_path / "chat.sqlite3"))
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(tmp_path / "chat-audit.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "task-runtime.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "task-runtime.lock"))
    db.init_databases()
    from app.modules.chat.adapters import learning as learning_client
    learning_client.configure_learning_client(base_url=None, enabled=False)


def test_conversations_and_messages_persist_independently(tmp_path, monkeypatch):
    _configure_databases(tmp_path, monkeypatch)

    first = chat_history.create_conversation()
    chat_history.append_user_message(first["id"], "سلام")
    chat_history.append_assistant_message(first["id"], "سلام، چطور می‌توانم کمک کنم؟", task_id=101)

    second = chat_history.create_conversation()
    chat_history.append_user_message(second["id"], "یک گفتگوی جدا")

    # A new conversation must not replace or hide the previous conversation.
    listed = {item["id"]: item for item in chat_history.list_conversations()}
    assert first["id"] in listed and second["id"] in listed
    assert listed[first["id"]]["title"] == "سلام"
    assert listed[first["id"]]["message_count"] == 2
    assert listed[second["id"]]["message_count"] == 1

    messages = chat_history.list_messages(first["id"])
    assert [(item["role"], item["content"]) for item in messages] == [
        ("user", "سلام"),
        ("assistant", "سلام، چطور می‌توانم کمک کنم؟"),
    ]
    assert chat_history.get_recent_history(first["id"]) == [
        {"role": "user", "content": "سلام"},
        {"role": "assistant", "content": "سلام، چطور می‌توانم کمک کنم؟"},
    ]


def test_stale_research_task_cannot_append_assistant_message(tmp_path, monkeypatch):
    _configure_databases(tmp_path, monkeypatch)
    task_manager.initialize_task_store()
    conversation = chat_history.create_conversation()
    payload = {
        "message": "Explain database transaction isolation.",
        "history": [],
        "conversation_id": conversation["id"],
    }
    task = task_manager.create_task("research.answer", payload, max_attempts=3)
    worker_id = "research-chat-worker"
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

    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        chat_history.append_assistant_message(
            conversation["id"],
            "A stale response must not be appended.",
            task_id=task["id"],
            task_context=context,
            expected_task_type="research.answer",
            expected_payload=payload,
        )

    with chat_storage.settings_connection() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM chat_messages WHERE task_id=?",
            (task["id"],),
        ).fetchone()[0]
    assert count == 0


def test_delete_conversation_removes_only_selected_conversation(tmp_path, monkeypatch):
    _configure_databases(tmp_path, monkeypatch)
    first = chat_history.create_conversation()
    chat_history.append_user_message(first["id"], "این گفتگو حذف شود")
    second = chat_history.create_conversation()
    chat_history.append_user_message(second["id"], "این گفتگو بماند")

    assert chat_history.delete_conversation(first["id"]) is True
    assert chat_history.get_conversation(first["id"]) is None
    assert [item["id"] for item in chat_history.list_conversations()] == [second["id"]]
    assert chat_history.list_messages(second["id"])[0]["content"] == "این گفتگو بماند"
    assert chat_history.delete_conversation(first["id"]) is False


def test_assistant_task_result_is_idempotent(tmp_path, monkeypatch):
    _configure_databases(tmp_path, monkeypatch)
    conversation = chat_history.create_conversation()

    first = chat_history.append_assistant_message(conversation["id"], "جواب", task_id=77)
    second = chat_history.append_assistant_message(conversation["id"], "جواب تکراری", task_id=77)

    assert first["id"] == second["id"]
    assert len(chat_history.list_messages(conversation["id"])) == 1


def test_unknown_conversation_is_not_silently_created(tmp_path, monkeypatch):
    _configure_databases(tmp_path, monkeypatch)

    try:
        chat_history.list_messages(999)
    except KeyError as exc:
        assert exc.args == (999,)
    else:
        raise AssertionError("Unknown conversation must return a not-found signal")


def test_research_worker_persists_assistant_reply(tmp_path, monkeypatch):
    from app import chat_research, research_tasks

    _configure_databases(tmp_path, monkeypatch)
    conversation = chat_history.create_conversation()
    chat_history.append_user_message(conversation["id"], "سلام")

    class Context:
        task_id = 202

        def checkpoint(self, value):
            return {"checkpoint": value, "status": "running"}

        def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
            assert expected_task_type == "research.answer"
            assert expected_payload["conversation_id"] == conversation["id"]

    monkeypatch.setattr(chat_research, "answer", lambda message, history, checkpoint=None: "پاسخ پایدار")
    result = research_tasks.handle_research_task(
        {"message": "سلام", "history": [], "conversation_id": conversation["id"]},
        None,
        Context(),
    )
    assert result["reply"] == "پاسخ پایدار"
    messages = chat_history.list_messages(conversation["id"])
    assert [(item["role"], item["content"]) for item in messages] == [
        ("user", "سلام"),
        ("assistant", "پاسخ پایدار"),
    ]
    assert messages[1]["task_id"] == 202



def test_assistant_answer_is_sent_through_versioned_learning_http_client(tmp_path, monkeypatch):
    import json
    from app.modules.chat.adapters import learning as learning_client

    _configure_databases(tmp_path, monkeypatch)
    requests = []

    class Response:
        status = 201
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit): return b'{"contract_version":1,"stored":true,"candidate_id":1}'

    class Opener:
        def open(self, request, timeout):
            requests.append((json.loads(request.data.decode("utf-8")), request.full_url, timeout))
            return Response()

    learning_client.configure_learning_client(base_url="http://127.0.0.1:8000", enabled=True)
    monkeypatch.setattr(learning_client.urllib.request, "build_opener", lambda *_args: Opener())
    conversation = chat_history.create_conversation()
    query = "Explain how SQL Server query plan operators affect execution performance."
    answer = (
        "A query plan is a tree of physical operators selected by the optimizer. "
        "Each operator consumes rows from its children and produces rows for its parent. "
        "The estimated and actual row counts help identify cardinality errors, while "
        "operator costs are estimates rather than measured elapsed time."
    )
    chat_history.append_user_message(conversation["id"], query)
    message = chat_history.append_assistant_message(conversation["id"], answer)

    assert len(requests) == 1
    payload, url, timeout = requests[0]
    assert url.endswith("/api/learning/v1/chat-candidates")
    assert payload["version"] == 1
    assert payload["conversation_id"] == conversation["id"]
    assert payload["message_id"] == message["id"]
    assert payload["user_query"] == query
    assert payload["answer"] == answer
    assert timeout <= 10


def test_research_answer_is_sent_with_task_provenance(tmp_path, monkeypatch):
    import json
    from app.modules.chat.adapters import learning as learning_client

    _configure_databases(tmp_path, monkeypatch)
    requests = []

    class Response:
        status = 201
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit): return b'{"contract_version":1,"stored":true,"candidate_id":2}'

    class Opener:
        def open(self, request, timeout):
            requests.append(json.loads(request.data.decode("utf-8")))
            return Response()

    learning_client.configure_learning_client(base_url="http://127.0.0.1:8000", enabled=True)
    monkeypatch.setattr(learning_client.urllib.request, "build_opener", lambda *_args: Opener())
    conversation = chat_history.create_conversation()
    chat_history.append_user_message(conversation["id"], "How do database indexes improve lookup performance?")
    answer = "A database index stores an ordered searchable representation of selected columns."
    chat_history.append_assistant_message(conversation["id"], answer, task_id=812)
    assert len(requests) == 1
    assert requests[0]["task_id"] == 812
    assert requests[0]["version"] == 1


def test_chat_candidate_http_failure_does_not_break_chat_persistence(tmp_path, monkeypatch):
    from app.modules.chat.adapters import learning as learning_client

    _configure_databases(tmp_path, monkeypatch)
    class OfflineOpener:
        def open(self, *_args, **_kwargs):
            raise OSError("Learning is offline")
    learning_client.configure_learning_client(base_url="http://127.0.0.1:8000", enabled=True)
    monkeypatch.setattr(learning_client.urllib.request, "build_opener", lambda *_args: OfflineOpener())
    conversation = chat_history.create_conversation()
    chat_history.append_user_message(conversation["id"], "Explain transactions.")
    message = chat_history.append_assistant_message(conversation["id"], "A transaction groups operations.")
    assert message["content"] == "A transaction groups operations."
    assert len(chat_history.list_messages(conversation["id"])) == 2


def test_chat_candidate_http_payload_does_not_truncate_long_answers(tmp_path, monkeypatch):
    import json
    from app.modules.chat.adapters import learning as learning_client

    _configure_databases(tmp_path, monkeypatch)
    requests = []
    class Response:
        status = 201
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit): return b'{"contract_version":1,"stored":true}'
    class Opener:
        def open(self, request, timeout):
            requests.append(json.loads(request.data.decode("utf-8")))
            return Response()
    learning_client.configure_learning_client(base_url="http://127.0.0.1:8000", enabled=True)
    monkeypatch.setattr(learning_client.urllib.request, "build_opener", lambda *_args: Opener())
    conversation = chat_history.create_conversation()
    query = "Explain SQL Server transaction log architecture."
    answer = "Transaction log detail. " * 3000
    chat_history.append_user_message(conversation["id"], query)
    chat_history.append_assistant_message(conversation["id"], answer)
    assert len(requests) == 1
    assert requests[0]["answer"] == answer
