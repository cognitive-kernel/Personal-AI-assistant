from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]


def _copy_package(source: Path, destination: Path) -> None:
    shutil.copytree(
        source,
        destination,
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "tests", "*.pyc"),
    )


def test_chat_stages_candidate_over_real_http_into_isolated_learning_package(tmp_path):
    chat_root = tmp_path / "chat-only"
    learning_root = tmp_path / "learning-only"
    chat_root.mkdir()
    learning_root.mkdir()
    _copy_package(ROOT / "app" / "modules" / "chat", chat_root / "chat")
    _copy_package(ROOT / "app" / "modules" / "learning", learning_root / "learning_module")

    assert sorted(path.name for path in chat_root.iterdir()) == ["chat"]
    assert sorted(path.name for path in learning_root.iterdir()) == ["learning_module"]

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]

    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)
    environment["LEARNING_ONLY_ROOT"] = str(learning_root)
    environment["LEARNING_MODULE_DB_PATH"] = str(tmp_path / "learning.sqlite3")
    environment["PORT"] = str(port)

    server_source = """
import os
import sys
sys.path.insert(0, os.environ["LEARNING_ONLY_ROOT"])
from fastapi import FastAPI
from learning_module.api.candidates import create_router
import uvicorn

app = FastAPI()
app.include_router(create_router(
    require_client=lambda: None,
    token_provider=lambda: None,
))
uvicorn.run(app, host="127.0.0.1", port=int(os.environ["PORT"]), log_level="error")
"""
    server = subprocess.Popen(
        [sys.executable, "-I", "-c", server_source],
        cwd=tmp_path,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if server.poll() is not None:
                _stdout, stderr = server.communicate()
                raise AssertionError(f"Isolated Learning API exited early: {stderr}")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    break
            except OSError:
                time.sleep(0.05)
        else:
            raise AssertionError("Isolated Learning API did not start listening.")

        client_environment = environment.copy()
        client_environment["CHAT_ONLY_ROOT"] = str(chat_root)
        client_environment["CHAT_LEARNING_API_BASE_URL"] = f"http://127.0.0.1:{port}"
        client_source = """
import os
import sys
sys.path.insert(0, os.environ["CHAT_ONLY_ROOT"])
from chat.adapters.learning import configure_learning_client, stage_candidate
from chat.domain.hooks import CandidateStagingEvent

configure_learning_client(
    base_url=os.environ["CHAT_LEARNING_API_BASE_URL"],
    timeout_seconds=2.0,
    enabled=True,
)
event = CandidateStagingEvent(
    version=1,
    conversation_id=41,
    message_id=43,
    user_message_id=42,
    task_id=None,
    user_query="Explain module isolation",
    answer="Each module owns its implementation.",
    created_at="2026-12-06T00:00:00Z",
)
if stage_candidate(event) is not True:
    raise SystemExit("Chat did not receive a successful Learning v1 acknowledgement.")
"""
        subprocess.run(
            [sys.executable, "-I", "-c", client_source],
            cwd=tmp_path,
            env=client_environment,
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
        )

        request = Request(
            f"http://127.0.0.1:{port}/api/learning/v1/chat-candidate-context",
            data=json.dumps({
                "version": 1,
                "topic": "module isolation",
                "max_candidates": 2,
                "max_chars": 2000,
            }).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "X-Contract-Version": "1",
            },
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))

        assert payload["contract_version"] == 1
        assert payload["trust"] == "unverified"
        assert payload["matched_count"] == 1
        assert payload["items"][0]["content"] == "Each module owns its implementation."
    finally:
        if server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
