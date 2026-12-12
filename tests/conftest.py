"""Shared deterministic fixtures for repository tests."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _isolate_runner_machine_state_policy(monkeypatch):
    """The controller requires machine scope. Tests configure that policy explicitly."""
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_REQUIRE_MACHINE_STATE_DIR", raising=False)


@pytest.fixture(autouse=True)
def _isolate_ai_learning_embedding_dependencies(monkeypatch):
    """Keep unit tests offline and deterministic; individual tests can override either stub."""
    from app.ai_learning import service

    monkeypatch.setattr(service, "get_settings", lambda: {})

    def deterministic_embeddings(texts, model=None):
        size = len(texts)
        return [[1.0 if index == column else 0.0 for column in range(size)]
                for index, _text in enumerate(texts)]

    monkeypatch.setattr(service, "ollama_embed", deterministic_embeddings)



@pytest.fixture
def shared_state_tmp_path(tmp_path, request, monkeypatch):
    """Return a writable test state path outside the simulated service home."""
    from app import autonomous_engineering_state as state
    from app import autonomous_engineering_state_broker_config as broker_config
    from scripts import autonomous_engineering_state_paths as paths

    monkeypatch.setattr(state, "_machine_configured_state_directory", lambda: "")
    monkeypatch.setattr(paths, "_machine_configured_state_directory", lambda: "")
    monkeypatch.setattr(broker_config, "configured_state_directory", lambda: None)
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_STATE_BACKEND", raising=False)
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", raising=False)
    monkeypatch.setenv("PROGRAMDATA", str(tmp_path / "ProgramData"))
    if os.name != "nt":
        # Keep the test mount outside the simulated service home in both this
        # process and real child processes launched by checkpoint integration tests.
        monkeypatch.setenv("HOME", "/nonexistent-home-for-shared-state-tests")
    result = tmp_path / "shared-state"
    result.mkdir(parents=True, exist_ok=True)
    request.addfinalizer(lambda: shutil.rmtree(result, ignore_errors=True))
    return result


@pytest.fixture
def isolated_lock_child(shared_state_tmp_path):
    """Point a child at the same disposable lock file as its parent."""
    return (
        "from app import autonomous_engineering_execution_lock as locks; "
        "from pathlib import Path; "
        f"locks.execution_state_directory = lambda: Path({str(shared_state_tmp_path)!r}); "
    )


@pytest.fixture
def checkpoint_workspace(tmp_path, monkeypatch):
    """Run actual checkpoint processes against a disposable Git checkout and state root."""
    from scripts import autonomous_engineering_checkpoint as checkpoint

    repository = tmp_path / "checkout"
    repository.mkdir()
    for folder in ("app", "scripts", "docs", "tests"):
        (repository / folder).mkdir()
    tracked = repository / "app" / "tracked.py"
    tracked.write_bytes(b"value = 1\n")
    subprocess.run(["git", "init", "--quiet"], cwd=repository, check=True)
    subprocess.run(["git", "add", "."], cwd=repository, check=True)
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgSign=false", "commit", "--quiet", "-m", "baseline"],
        cwd=repository, check=True,
    )
    base_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repository, text=True).strip()
    tracked.write_bytes(b"value = 2\n")
    state = tmp_path / "state"
    state.mkdir()
    launcher = tmp_path / "watcher.py"
    # Inject only filesystem locations in the child. It runs the checkout's
    # watcher, Git operations and OS process identity checks without touching
    # the developer worktree or a provisioned Runner's registered state.
    launcher.write_text(
        "from pathlib import Path\n"
        "from scripts import autonomous_engineering_checkpoint as checkpoint\n"
        "root = Path(__file__).resolve().parent\n"
        "checkpoint.ROOT = root / 'checkout'\n"
        "checkpoint.store_dir = lambda: root / 'state'\n"
        "raise SystemExit(checkpoint.main())\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(checkpoint, "ROOT", repository)
    monkeypatch.setattr(checkpoint, "store_dir", lambda: state)
    return repository, state, launcher, base_sha


@pytest.fixture(autouse=True)
def _isolate_knowledge_module_database(tmp_path, monkeypatch):
    """Keep the Knowledge module's private SQLite database isolated per test."""
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(tmp_path / "knowledge.sqlite3"))
    monkeypatch.setenv("QUALITY_DB_PATH", str(tmp_path / "quality.sqlite3"))


@pytest.fixture(autouse=True)
def _isolate_module_owned_databases(tmp_path, monkeypatch):
    """Give each test an independent database for modules that have left the Host store."""
    monkeypatch.setenv("LEARNING_MODULE_DB_PATH", str(tmp_path / "learning-module.sqlite3"))
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(tmp_path / "chat-module.sqlite3"))
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(tmp_path / "chat-audit.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "task-runtime.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "task-runtime.lock"))
    monkeypatch.setenv("SANDBOX_DB_PATH", str(tmp_path / "sandbox-module.sqlite3"))
    monkeypatch.setenv("PROGRAMMING_DB_PATH", str(tmp_path / "programming-module.sqlite3"))
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience-module.sqlite3"))
    monkeypatch.setenv("RESEARCH_DB_PATH", str(tmp_path / "research-module.sqlite3"))
    monkeypatch.setenv("SELF_IMPROVEMENT_DB_PATH", str(tmp_path / "self-improvement-module.sqlite3"))
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(tmp_path / "cloud-resources-module.sqlite3"))
