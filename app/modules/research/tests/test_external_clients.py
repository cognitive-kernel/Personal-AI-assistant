import json

from research.infrastructure import chat_audit_client, chat_client, experience_client, ollama_client, task_runtime_client


class _Response:
    def __init__(self, value): self.value = json.dumps(value).encode()
    def __enter__(self): return self
    def __exit__(self, *_args): return False
    def read(self, size=-1): return self.value[:size]


class _Opener:
    def __init__(self, response): self.response=response; self.requests=[]
    def open(self, request, timeout): self.requests.append((request, timeout)); return _Response(self.response)


def test_chat_audit_client_sends_versioned_contract_and_validates_id(monkeypatch):
    monkeypatch.setattr(chat_audit_client, "_origin", lambda: "http://127.0.0.1:8000")
    monkeypatch.setenv("CHAT_API_TOKEN", "audit-token")
    opener = _Opener({"contract_version": 1, "id": 12})
    monkeypatch.setattr(chat_audit_client, "build_opener", lambda *_args: opener)
    result = chat_audit_client.record_research_run(
        question="question", answer="answer", sources=[], review_status="passed_model_assisted"
    )
    assert result == 12
    request, timeout = opener.requests[0]
    assert request.full_url == "http://127.0.0.1:8000/api/chat/v1/research-audit"
    assert request.get_header("X-contract-version") == "1"
    assert request.get_header("Authorization") == "Bearer audit-token"
    assert timeout == chat_audit_client._TIMEOUT


def test_experience_client_uses_versioned_search_and_fails_empty(monkeypatch):
    monkeypatch.setattr(experience_client, "_origin", lambda: "http://127.0.0.1:8000")
    opener = _Opener({"verified": [{"id": 3}], "unverified": []})
    monkeypatch.setattr(experience_client, "build_opener", lambda *_args: opener)
    assert experience_client.search_relevant_experiences("python") == [{"id": 3}]
    request, _timeout = opener.requests[0]
    assert request.full_url.startswith("http://127.0.0.1:8000/api/experience/v1/experiences/search?")
    assert request.get_header("X-contract-version") == "1"


def test_ollama_client_uses_its_own_configured_endpoint(monkeypatch):
    monkeypatch.setenv("RESEARCH_OLLAMA_MODEL", "test-model")
    monkeypatch.setenv("RESEARCH_OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    opener = _Opener({"message": {"content": "generated"}})
    monkeypatch.setattr(ollama_client, "build_opener", lambda *_args: opener)
    assert ollama_client.chat("hello", system_prompt="system") == "generated"
    request, _timeout = opener.requests[0]
    assert request.full_url == "http://127.0.0.1:11434/api/chat"
    payload = json.loads(request.data)
    assert payload["model"] == "test-model"
    assert payload["messages"][0] == {"role": "system", "content": "system"}


def test_ollama_client_invalid_timeout_uses_safe_default(monkeypatch):
    monkeypatch.setenv("RESEARCH_OLLAMA_MODEL", "test-model")
    monkeypatch.setenv("RESEARCH_OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("RESEARCH_OLLAMA_TIMEOUT_SECONDS", "not-a-number")
    opener = _Opener({"message": {"content": "generated"}})
    monkeypatch.setattr(ollama_client, "build_opener", lambda *_args: opener)
    assert ollama_client.chat("hello") == "generated"
    _request, timeout = opener.requests[0]
    assert timeout == 45.0


def test_task_runtime_client_uses_versioned_create_get_and_checkpoint_contracts(monkeypatch):
    monkeypatch.setattr(task_runtime_client, "_origin", lambda: "http://127.0.0.1:8080")
    monkeypatch.setenv("TASK_RUNTIME_API_TOKEN", "task-token")
    create_opener = _Opener({
        "id": 14,
        "task_type": "research.answer",
        "status": "queued",
        "payload": {"message": "query"},
    })
    monkeypatch.setattr(task_runtime_client, "build_opener", lambda *_args: create_opener)
    created = task_runtime_client.create_managed_task(
        "research.answer",
        {"message": "query"},
        dedupe_key="research:test",
        max_attempts=2,
    )
    assert created["id"] == 14
    request, timeout = create_opener.requests[0]
    assert request.full_url == "http://127.0.0.1:8080/api/tasks/v1/managed"
    assert request.get_header("X-contract-version") == "1"
    assert request.get_header("Authorization") == "Bearer task-token"
    assert json.loads(request.data)["max_attempts"] == 2
    assert timeout == task_runtime_client._TIMEOUT_SECONDS

    lookup_opener = _Opener({
        "contract_version": 1,
        "task": {"id": 14, "task_type": "research.answer", "status": "running"},
    })
    monkeypatch.setattr(task_runtime_client, "build_opener", lambda *_args: lookup_opener)
    assert task_runtime_client.get_task(14)["status"] == "running"
    assert lookup_opener.requests[0][0].full_url == "http://127.0.0.1:8080/api/tasks/v1/get"
    assert lookup_opener.requests[0][0].get_method() == "POST"
    assert json.loads(lookup_opener.requests[0][0].data) == {"contract_version": 1, "task_id": 14}

    checkpoint_opener = _Opener({
        "contract_version": 1,
        "task": {"id": 14, "status": "running", "checkpoint": {"phase": "answer"}},
    })
    monkeypatch.setattr(task_runtime_client, "build_opener", lambda *_args: checkpoint_opener)
    saved = task_runtime_client.save_checkpoint(
        14, "worker-1", 3, {"phase": "answer"}
    )
    assert saved["checkpoint"] == {"phase": "answer"}
    request, _timeout = checkpoint_opener.requests[0]
    assert request.full_url == "http://127.0.0.1:8080/api/tasks/v1/checkpoint"
    assert json.loads(request.data) == {
        "contract_version": 1,
        "task_id": 14,
        "worker_id": "worker-1",
        "lease_epoch": 3,
        "checkpoint": {"phase": "answer"},
    }


def test_chat_client_uses_versioned_conversation_endpoints(monkeypatch):
    monkeypatch.setattr(chat_client, "_origin", lambda: "http://127.0.0.1:8000")
    monkeypatch.setenv("CHAT_API_TOKEN", "chat-token")
    opener = _Opener({
        "contract_version": 1,
        "conversation": {"id": 22},
        "messages": [
            {"role": "user", "content": "question"},
            {"role": "assistant", "content": "answer"},
        ],
    })
    monkeypatch.setattr(chat_client, "build_opener", lambda *_args: opener)
    assert chat_client.get_conversation(22) == {"id": 22}
    assert chat_client.get_recent_history(22) == [
        {"role": "user", "content": "question"},
        {"role": "assistant", "content": "answer"},
    ]
    request, _timeout = opener.requests[0]
    assert request.full_url == "http://127.0.0.1:8000/api/chat/v1/conversations/messages"
    assert request.get_method() == "POST"
    assert json.loads(request.data) == {"action": "get", "conversation_id": 22}
    assert request.get_header("X-contract-version") == "1"
    assert request.get_header("Authorization") == "Bearer chat-token"

    append_opener = _Opener({
        "contract_version": 1,
        "message": {"id": 30, "role": "assistant", "content": "result"},
    })
    monkeypatch.setattr(chat_client, "build_opener", lambda *_args: append_opener)
    message = chat_client.append_assistant_message(22, "result", task_id=14)
    assert message["id"] == 30
    assert append_opener.requests[0][0].full_url == "http://127.0.0.1:8000/api/chat/v1/conversations/messages"
    assert json.loads(append_opener.requests[0][0].data) == {
        "role": "assistant",
        "content": "result",
        "task_id": 14,
        "action": "append",
        "conversation_id": 22,
    }


def test_research_task_binds_checkpoint_and_chat_persistence_to_module_clients(monkeypatch):
    from research.application import tasks

    captured = {"checkpoints": []}

    def answer(message, history, *, checkpoint):
        checkpoint({"phase": "answer"})
        return "research answer"

    monkeypatch.setattr(tasks.research_chat, "answer", answer)
    monkeypatch.setattr(
        tasks.task_runtime_client,
        "get_task",
        lambda task_id: {"id": task_id, "status": "running", "worker_id": "worker-1", "lease_epoch": 3},
    )
    def save_checkpoint(task_id, worker_id, lease_epoch, value):
        captured["checkpoints"].append((task_id, worker_id, lease_epoch, value))
        return {"status": "running"}

    def append_assistant_message(conversation_id, content, task_id=None):
        captured["reply"] = (conversation_id, content, task_id)
        return {"id": 1}

    monkeypatch.setattr(tasks.task_runtime_client, "save_checkpoint", save_checkpoint)
    monkeypatch.setattr(tasks.chat_client, "append_assistant_message", append_assistant_message)

    result = tasks.handle_research_task(
        {"message": "question", "history": [], "conversation_id": 22},
        task_id=14,
        worker_id="worker-1",
        lease_epoch=3,
    )

    assert captured["checkpoints"][0][:3] == (14, "worker-1", 3)
    assert captured["checkpoints"][0][3]["phase"] == "research_task_started"
    assert any(item[3]["phase"] == "answer" for item in captured["checkpoints"])
    assert captured["checkpoints"][-1][3]["phase"] == "research_task_completed"
    assert captured["reply"] == (22, "research answer", 14)
    assert result["reply"] == "research answer"


def test_research_plan_handler_uses_module_owned_lease_checkpoint_model_and_history_clients(monkeypatch):
    from research.application import plan_tasks

    captured = {"checkpoints": []}
    monkeypatch.setattr(
        plan_tasks.task_runtime_client,
        "get_task",
        lambda task_id: {
            "id": task_id,
            "status": "running",
            "worker_id": "worker-plan",
            "lease_epoch": 7,
        },
    )

    def save_checkpoint(task_id, worker_id, lease_epoch, value):
        captured["checkpoints"].append((task_id, worker_id, lease_epoch, value))
        return {"status": "running"}

    monkeypatch.setattr(plan_tasks.task_runtime_client, "save_checkpoint", save_checkpoint)
    monkeypatch.setattr(
        plan_tasks.ollama_client,
        "chat",
        lambda *_args, **_kwargs: json.dumps({
            "steps": [
                {
                    "question": "Question one",
                    "source_focus": "official documentation",
                    "acceptance_criteria": "a primary source",
                },
                {
                    "question": "Question two",
                    "source_focus": "official documentation",
                    "acceptance_criteria": "a primary source",
                },
            ]
        }),
    )

    def answer(_message, _history, *, checkpoint):
        checkpoint({"phase": "answering", "source_count": 1})
        return "source-backed answer"

    monkeypatch.setattr(plan_tasks, "answer", answer)
    monkeypatch.setattr(plan_tasks, "record_run", lambda result: 77)

    result = plan_tasks.handle_research_plan_task(
        {"goal": "compare two documented approaches", "max_steps": 2},
        None,
        task_id=51,
        worker_id="worker-plan",
        lease_epoch=7,
    )

    assert result["completed_steps"] == 2
    assert result["total_steps"] == 2
    assert result["run_record_id"] == 77
    assert result["run_persistence"] == "saved"
    assert result["results"][0]["answer"] == "source-backed answer"
    assert all(item[:3] == (51, "worker-plan", 7) for item in captured["checkpoints"])
    assert captured["checkpoints"][-1][3]["phase"] == "step_completed"

def test_research_task_rejects_stale_lease_before_answer_or_persistence(monkeypatch):
    import pytest
    from research.application import tasks

    calls = []
    monkeypatch.setattr(
        tasks.task_runtime_client,
        "get_task",
        lambda task_id: {
            "id": task_id,
            "status": "running",
            "worker_id": "worker-1",
            "lease_epoch": 4,
        },
    )
    monkeypatch.setattr(
        tasks.research_chat,
        "answer",
        lambda *_args, **_kwargs: calls.append("answer") or "stale answer",
    )
    monkeypatch.setattr(
        tasks.task_runtime_client,
        "save_checkpoint",
        lambda *_args, **_kwargs: calls.append("checkpoint"),
    )
    monkeypatch.setattr(
        tasks.chat_client,
        "append_assistant_message",
        lambda *_args, **_kwargs: calls.append("persist"),
    )

    with pytest.raises(tasks.ResearchTaskInterrupted, match="no longer owns"):
        tasks.handle_research_task(
            {"message": "question", "history": [], "conversation_id": 22},
            task_id=14,
            worker_id="worker-1",
            lease_epoch=3,
        )

    assert calls == []

