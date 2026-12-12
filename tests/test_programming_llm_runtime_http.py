from __future__ import annotations

import socket
import threading
import time

import uvicorn

from app.modules.llm_runtime.adapters import ollama
from app.modules.llm_runtime.api.app import create_app
from app.modules.programming.adapters.llm_runtime import LLMRuntimeClient


def test_programming_calls_active_llm_runtime_over_http(monkeypatch):
    captured = {}

    def fake_chat(message, history=None, system_prompt=None, *, purpose="chat", **_kwargs):
        captured.update(message=message, system_prompt=system_prompt, purpose=purpose)
        return "response from LLM Runtime"

    monkeypatch.setattr(ollama, "chat", fake_chat)
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(128)
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(
        create_app(), host="127.0.0.1", port=port,
        log_level="critical", access_log=False, lifespan="off",
    ))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 5
    try:
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.01)
        assert server.started, "LLM Runtime test server did not start"
        client = LLMRuntimeClient(
            base_url=f"http://127.0.0.1:{port}",
            timeout_seconds=3,
        )
        assert client.chat("write a Python function", system_prompt="do not execute") == "response from LLM Runtime"
        assert captured == {
            "message": "write a Python function",
            "system_prompt": "do not execute",
            "purpose": "programming",
        }
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        sock.close()
