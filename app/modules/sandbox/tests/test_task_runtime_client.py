import json

from sandbox_runner.infrastructure import task_runtime_client as client


class _Response:
    def __init__(self, value):
        self._value = value

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, _limit):
        return json.dumps(self._value).encode("utf-8")


class _Opener:
    def __init__(self, response, captured):
        self.response = response
        self.captured = captured

    def open(self, request, timeout):
        self.captured["url"] = request.full_url
        self.captured["method"] = request.get_method()
        self.captured["headers"] = dict(request.header_items())
        self.captured["body"] = json.loads(request.data.decode("utf-8")) if request.data else None
        self.captured["timeout"] = timeout
        return self.response


def test_create_managed_task_uses_versioned_loopback_http_contract(monkeypatch):
    captured = {}
    task = {
        "id": 41,
        "task_type": "sandbox.run_python",
        "payload": {"source_code": "print(1)"},
        "status": "queued",
    }
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "http://127.0.0.1:8080")
    monkeypatch.setenv("TASK_RUNTIME_API_TOKEN", "test-token")
    monkeypatch.setenv("SANDBOX_TASK_RUNTIME_ENABLED", "true")
    monkeypatch.setattr(
        client,
        "build_opener",
        lambda *_handlers: _Opener(_Response(task), captured),
    )

    result = client.create_managed_task(
        "sandbox.run_python",
        {"source_code": "print(1)"},
        dedupe_key="sandbox-api:test",
        priority=7,
    )

    assert result == task
    assert captured["url"] == "http://127.0.0.1:8080/api/tasks/v1/managed"
    assert captured["method"] == "POST"
    assert captured["body"] == {
        "contract_version": 1,
        "task_type": "sandbox.run_python",
        "payload": {"source_code": "print(1)"},
        "dedupe_key": "sandbox-api:test",
        "priority": 7,
        "max_attempts": 1,
    }
    assert captured["timeout"] == client._TIMEOUT_SECONDS
    assert captured["headers"]["Authorization"] == "Bearer test-token"
    assert captured["headers"]["X-contract-version"] == "1"


def test_create_managed_task_degrades_when_disabled_or_non_loopback(monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "http://127.0.0.1:8080")
    monkeypatch.setenv("SANDBOX_TASK_RUNTIME_ENABLED", "false")
    assert client.create_managed_task("sandbox.run_python", {}, dedupe_key="sandbox-api:disabled") is None

    monkeypatch.setenv("SANDBOX_TASK_RUNTIME_ENABLED", "true")
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "https://task-runtime.example.com")
    assert client.create_managed_task("sandbox.run_python", {}, dedupe_key="sandbox-api:remote") is None


def test_create_managed_task_degrades_on_invalid_response(monkeypatch):
    captured = {}
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "http://localhost:8080")
    monkeypatch.setenv("SANDBOX_TASK_RUNTIME_ENABLED", "true")
    monkeypatch.setattr(
        client,
        "build_opener",
        lambda *_handlers: _Opener(_Response({"unexpected": True}), captured),
    )

    assert client.create_managed_task("sandbox.run_python", {}, dedupe_key="sandbox-api:invalid") is None


def test_list_terminal_task_ids_uses_versioned_task_runtime_api(monkeypatch):
    captured = {}
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "http://localhost:8080")
    monkeypatch.setenv("TASK_RUNTIME_API_TOKEN", "test-token")
    monkeypatch.setenv("SANDBOX_TASK_RUNTIME_ENABLED", "true")
    monkeypatch.setattr(
        client,
        "build_opener",
        lambda *_handlers: _Opener(
            _Response({"contract_version": 1, "task_ids": [7, 3, 7]}),
            captured,
        ),
    )

    assert client.list_terminal_task_ids(limit=20, min_terminal_age_seconds=45) == [3, 7]
    assert captured["url"].startswith("http://localhost:8080/api/tasks/v1/terminal-ids?")
    assert captured["method"] == "GET"
    assert captured["timeout"] == client._TIMEOUT_SECONDS
    assert captured["headers"]["X-contract-version"] == "1"


def test_list_terminal_task_ids_falls_back_to_empty_list(monkeypatch):
    captured = {}
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "http://127.0.0.1:8080")
    monkeypatch.setenv("SANDBOX_TASK_RUNTIME_ENABLED", "true")
    monkeypatch.setattr(
        client,
        "build_opener",
        lambda *_handlers: _Opener(_Response({"contract_version": 2, "task_ids": [1]}), captured),
    )

    assert client.list_terminal_task_ids() == []
