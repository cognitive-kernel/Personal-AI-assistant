from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

import pytest

from cloud_resources.infrastructure import http_clients


class ContractServer:
    def __init__(self) -> None:
        self.requests: list[tuple[str, str, dict | None]] = []
        self.task = {
            "id": 7,
            "task_type": "cloud.discover_resources",
            "status": "running",
            "worker_id": "worker-1",
            "lease_epoch": 3,
            "checkpoint": {"phase": "started"},
            "payload": {"trigger": "manual"},
            "payload": {"trigger": "manual"},
        }
        self.consent = {"enabled": True, "user_consent": True, "consented_at": "2026-12-08T00:00:00Z"}

    def response(self, method: str, path: str, payload: dict | None) -> tuple[int, dict]:
        self.requests.append((method, path, payload))
        if method == "GET" and path == "/api/tasks/v1/7":
            return 200, {"contract_version": 1, "task": self.task}
        if method == "GET" and path == "/api/tasks/v1/by-dedupe-key/cloud-discovery":
            return 200, self.task
        if method == "POST" and path == "/api/tasks/v1/managed":
            return 202, {
                "id": 81,
                "task_type": payload["task_type"],
                "status": "queued",
                "worker_id": None,
                "lease_epoch": 0,
            }
        if method == "POST" and path == "/api/tasks/v1/7/checkpoint":
            return 200, {
                "contract_version": 1,
                "task": {**self.task, "checkpoint": payload["checkpoint"]},
            }
        if method == "POST" and path == "/api/research/v1/sources/discover":
            return 200, {
                "contract_version": 1,
                "sources": [{
                    "url": "https://docs.example.org/free-compute",
                    "title": "Official compute documentation",
                    "text": "Free compute instances include explicit monthly quotas.",
                    "publication_date": "2026-11-01",
                    "last_updated": "2026-12-01",
                }],
                "diagnostics": {
                    "search_provider_diagnostics": [{"provider": "test", "status": "ok"}],
                    "fetch_diagnostics": {"accepted": 1},
                },
            }
        if method == "POST" and path == "/api/research/v1/sources/fetch":
            return 200, {
                "contract_version": 1,
                "source": {
                    "url": payload["url"],
                    "title": "Fetched official page",
                    "text": "Verified source text.",
                    "publication_date": None,
                    "last_updated": None,
                },
            }
        if method == "GET" and path == "/api/cloud-resources/kaggle-quota":
            return 200, {
                "consent": self.consent,
                "snapshots": [{"observed_at": "2026-12-08T00:00:00Z"}],
                "consent_events": [],
            }
        if method == "PATCH" and path == "/api/cloud-resources/kaggle-quota/consent":
            self.consent = {
                "enabled": payload["enabled"],
                "user_consent": payload["user_consent"],
                "executable_path": payload["executable_path"],
            }
            return 200, {
                "consent": self.consent,
                "snapshots": [],
                "consent_events": [{"event": "consent_updated"}],
            }
        if method == "POST" and path == "/api/cloud-resources/kaggle-quota/refresh":
            return 200, {
                "consent": self.consent,
                "snapshots": [{"observed_at": "2026-12-08T01:00:00Z"}],
                "consent_events": [],
            }
        if method == "GET" and path == "/api/cloud-resources/oci-limits":
            return 200, {
                "consent": {"enabled": False, "user_consent": False},
                "snapshots": [],
                "consent_events": [],
            }
        return 404, {"detail": "not found"}


@contextmanager
def _contract_server(contract: ContractServer | None = None):
    state = contract or ContractServer()

    class Handler(BaseHTTPRequestHandler):
        def _read_json(self):
            length = int(self.headers.get("content-length", "0"))
            if length > 1_000_000:
                raise ValueError("request too large")
            raw = self.rfile.read(length) if length else b"{}"
            return json.loads(raw.decode("utf-8"))

        def _send(self, status_code: int, value: dict):
            raw = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            code, value = state.response("GET", self.path, None)
            self._send(code, value)

        def do_POST(self):
            try:
                payload = self._read_json()
            except Exception:
                self._send(400, {"detail": "invalid"})
                return
            code, value = state.response("POST", self.path, payload)
            self._send(code, value)

        def do_PATCH(self):
            try:
                payload = self._read_json()
            except Exception:
                self._send(400, {"detail": "invalid"})
                return
            code, value = state.response("PATCH", self.path, payload)
            self._send(code, value)

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", state
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()


def _enable_all(monkeypatch, origin: str):
    monkeypatch.setenv("CLOUD_RESOURCES_TASK_RUNTIME_ENABLED", "1")
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", origin)
    monkeypatch.setenv("CLOUD_RESOURCES_RESEARCH_ENABLED", "1")
    monkeypatch.setenv("CLOUD_RESOURCES_RESEARCH_API_BASE_URL", origin)
    monkeypatch.setenv("CLOUD_RESOURCES_CLOUD_QUOTA_ENABLED", "1")
    monkeypatch.setenv("CLOUD_RESOURCES_CLOUD_QUOTA_API_BASE_URL", origin)


def test_task_runtime_http_contract_active_managed_task_checkpoint_and_lease(monkeypatch):
    with _contract_server() as (origin, server):
        _enable_all(monkeypatch, origin)
        task = http_clients.task_runtime.get_task(7)
        assert task["id"] == 7
        assert http_clients.task_runtime.get_task_by_dedupe_key("cloud-discovery")["id"] == 7

        scheduled = datetime(2026, 12, 9, 0, 0, tzinfo=timezone.utc)
        created = http_clients.task_runtime.create_task(
            "cloud.discover_resources",
            {"trigger": "scheduled"},
            dedupe_key="cloud-discovery-2026-12-09",
            scheduled_at=scheduled,
            priority=-10,
            max_attempts=1,
        )
        assert created["id"] == 81

        context = http_clients.RemoteTaskContext(
            task_id=7, worker_id="worker-1", lease_epoch=3
        )
        context.assert_current(
            expected_task_type="cloud.discover_resources",
            expected_payload={"trigger": "manual"},
        )
        saved = context.checkpoint({"phase": "source_fetch"})
        assert saved["checkpoint"] == {"phase": "source_fetch"}

        managed_request = next(
            payload for method, path, payload in server.requests
            if method == "POST" and path == "/api/tasks/v1/managed"
        )
        assert managed_request["scheduled_at"] == scheduled.isoformat()
        assert managed_request["contract_version"] == 1
        assert managed_request["task_type"] == "cloud.discover_resources"
        checkpoint_request = next(
            payload for method, path, payload in server.requests
            if method == "POST" and path == "/api/tasks/v1/7/checkpoint"
        )
        assert checkpoint_request["worker_id"] == "worker-1"
        assert checkpoint_request["lease_epoch"] == 3


def test_research_http_contract_active_discover_and_fetch(monkeypatch):
    with _contract_server() as (origin, server):
        _enable_all(monkeypatch, origin)
        sources = http_clients.research_sources.discover_sources(
            "official free compute quotas", limit=3
        )
        assert len(sources) == 1
        assert sources[0].publication_date == "2026-11-01"
        assert sources.search_provider_diagnostics[0]["status"] == "ok"

        fetched = http_clients.research_sources.fetch_public_document(
            "https://docs.example.org/free-compute",
            "Official page",
            max_chars=4000,
        )
        assert fetched.title == "Fetched official page"
        fetch_request = next(
            payload for method, path, payload in server.requests
            if method == "POST" and path == "/api/research/v1/sources/fetch"
        )
        assert fetch_request["contract_version"] == 1
        assert fetch_request["max_chars"] == 4000


def test_cloud_quota_http_contract_active_reads_consent_and_refresh(monkeypatch):
    with _contract_server() as (origin, server):
        _enable_all(monkeypatch, origin)
        consent = http_clients.cloud_quota.get_provider_consent()
        assert consent["enabled"] is True

        updated = http_clients.cloud_quota.record_provider_consent(
            enabled=True,
            user_consent=True,
            executable_path="/usr/bin/kaggle",
        )
        assert updated["executable_path"] == "/usr/bin/kaggle"

        snapshots = http_clients.cloud_quota.save_provider_quota_snapshot()
        assert snapshots[0]["observed_at"] == "2026-12-08T01:00:00Z"
        assert http_clients.cloud_quota.get_oci_limit_consent()["enabled"] is False
        methods = [(method, path) for method, path, _payload in server.requests]
        assert ("PATCH", "/api/cloud-resources/kaggle-quota/consent") in methods
        assert ("POST", "/api/cloud-resources/kaggle-quota/refresh") in methods


def test_optional_peer_flags_disabled_fail_closed_with_typed_errors(monkeypatch):
    monkeypatch.setenv("CLOUD_RESOURCES_TASK_RUNTIME_ENABLED", "0")
    monkeypatch.setenv("CLOUD_RESOURCES_RESEARCH_ENABLED", "0")
    monkeypatch.setenv("CLOUD_RESOURCES_CLOUD_QUOTA_ENABLED", "0")

    with pytest.raises(http_clients.TaskManagerError):
        http_clients.task_runtime.get_task(1)
    with pytest.raises(http_clients.ExternalServiceUnavailable):
        http_clients.research_sources.discover_sources("compute", limit=1)
    with pytest.raises(http_clients.CloudQuotaStoreError):
        http_clients.cloud_quota.get_provider_consent()


def test_optional_peer_unreachable_returns_typed_unavailable_errors(monkeypatch):
    _enable_all(monkeypatch, "http://127.0.0.1:1")

    with pytest.raises(http_clients.TaskManagerError):
        http_clients.task_runtime.get_task(1)
    with pytest.raises(http_clients.ExternalServiceUnavailable):
        http_clients.research_sources.discover_sources("compute", limit=1)
    with pytest.raises(http_clients.CloudQuotaStoreError):
        http_clients.cloud_quota.get_provider_consent()


def test_research_unknown_contract_version_is_rejected(monkeypatch):
    class InvalidContract(ContractServer):
        def response(self, method, path, payload):
            if method == "POST" and path == "/api/research/v1/sources/discover":
                return 200, {"contract_version": 2, "sources": []}
            return super().response(method, path, payload)

    with _contract_server(InvalidContract()) as (origin, _server):
        monkeypatch.setenv("CLOUD_RESOURCES_RESEARCH_ENABLED", "1")
        monkeypatch.setenv("CLOUD_RESOURCES_RESEARCH_API_BASE_URL", origin)
        with pytest.raises(http_clients.ExternalServiceUnavailable):
            http_clients.research_sources.discover_sources("compute", limit=1)


def test_module_owned_http_clients_use_declared_bounded_timeouts(monkeypatch):
    calls = []

    class Response:
        def __init__(self, value):
            self.payload = json.dumps(value).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit):
            return self.payload

    class Opener:
        def open(self, request, *, timeout):
            calls.append((request.full_url, timeout))
            if "/api/tasks/v1/7" in request.full_url:
                return Response({
                    "contract_version": 1,
                    "task": {
                        "id": 7, "task_type": "cloud.discover_resources",
                        "status": "running", "worker_id": "w", "lease_epoch": 1,
                    },
                })
            if "/api/research/v1/sources/discover" in request.full_url:
                return Response({
                    "contract_version": 1, "sources": [], "diagnostics": {},
                })
            if "/api/cloud-resources/kaggle-quota" in request.full_url:
                return Response({
                    "consent": {"enabled": False}, "snapshots": [], "consent_events": [],
                })
            raise AssertionError(request.full_url)

    monkeypatch.setattr(http_clients, "build_opener", lambda *_args: Opener())
    monkeypatch.setenv("CLOUD_RESOURCES_TASK_RUNTIME_ENABLED", "1")
    monkeypatch.setenv("TASK_RUNTIME_API_BASE_URL", "http://127.0.0.1:8081")
    monkeypatch.setenv("CLOUD_RESOURCES_RESEARCH_ENABLED", "1")
    monkeypatch.setenv("CLOUD_RESOURCES_RESEARCH_API_BASE_URL", "http://127.0.0.1:8000")
    monkeypatch.setenv("CLOUD_RESOURCES_CLOUD_QUOTA_ENABLED", "1")
    monkeypatch.setenv("CLOUD_RESOURCES_CLOUD_QUOTA_API_BASE_URL", "http://127.0.0.1:8012")

    http_clients.task_runtime.get_task(7)
    http_clients.research_sources.discover_sources("compute", limit=1)
    http_clients.cloud_quota.get_provider_consent()

    assert [timeout for _url, timeout in calls] == [4.0, 15.0, 15.0]
