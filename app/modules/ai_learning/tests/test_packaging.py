from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def _install(module_root: Path, target: Path, extra: str | None = None) -> None:
    target.mkdir()
    requirement = f".[{extra}]" if extra else str(module_root)
    command = [sys.executable, "-m", "pip", "install", "--target", str(target), requirement]
    if extra is None:
        command.insert(4, "--no-deps")
    subprocess.run(
        command,
        cwd=module_root if extra else None,
        check=True,
        capture_output=True,
        text=True,
    )


def test_core_package_installs_without_host_or_optional_dependencies(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "core-target"
    _install(module_root, target)
    database = tmp_path / "standalone-ai-learning.sqlite3"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["AI_LEARNING_DB_PATH"] = str(database)
    probe = (
        "import importlib.util, sys; "
        f"sys.path.insert(0, {str(target)!r}); "
        "import ai_learning; "
        "from ai_learning import service, browser_automation, integration; "
        "from ai_learning.infrastructure.database import initialize_store; "
        "assert callable(ai_learning.evaluate_answer); "
        "assert callable(service.create_course); "
        "assert callable(service.configure_runtime); "
        "assert callable(browser_automation.start_outline) and callable(browser_automation.start_lesson_run); "
        "assert callable(integration.retrieve_context); "
        "initialize_store(); "
        "assert all(importlib.util.find_spec(name) is None for name in ('fastapi','pydantic','uvicorn','httpx','playwright')); "
        "assert not any(name == 'app' or name.startswith('app.') for name in sys.modules); "
        "assert not any(name.startswith('ai_learning.api') for name in sys.modules)"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-c", probe],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, (
        "AI Learning core clean-install probe failed.\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )
    installed_package = target / "ai_learning"
    assert (installed_package / "assets" / "dashboard" / "index.html").is_file()
    assert (installed_package / "assets" / "dashboard" / "app.js").is_file()
    assert (installed_package / "assets" / "browser_extension" / "manifest.json").is_file()
    assert database.is_file()


def test_http_extra_exposes_host_free_api_and_ui(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "http-target"
    _install(module_root, target, "http")
    probe = (
        "import sys; "
        f"sys.path.insert(0, {str(target)!r}); "
        "from ai_learning.api.app import create_app; "
        "from ai_learning.api import routes, ui; "
        "paths = set(create_app().openapi()['paths']); "
        "assert '/healthz' in paths; "
        "assert '/api/ai-learning/status' in paths; "
        "assert '/ai-learning' in paths; "
        "assert routes.router is not None and ui.router is not None"
    )
    completed = subprocess.run(
        [sys.executable, "-I", "-c", probe],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_server_extra_exposes_standalone_console_entrypoint(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "server-target"
    _install(module_root, target, "server")
    probe = (
        "import sys; "
        f"sys.path.insert(0, {str(target)!r}); "
        "from importlib.metadata import distribution; "
        "entries = distribution('portable-ai-learning').entry_points; "
        "assert any(entry.group == 'console_scripts' and entry.name == 'portable-ai-learning' for entry in entries); "
        "from ai_learning.api.app import create_app; "
        "assert '/healthz' in create_app().openapi()['paths']"
    )
    completed = subprocess.run(
        [sys.executable, "-I", "-c", probe],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_optional_browser_runtime_contract_is_declared():
    root = Path(__file__).resolve().parents[1]
    manifest = (root / "module.toml").read_text(encoding="utf-8")
    assert "[optional_dependencies.playwright_browser]" in manifest
    assert "enabled_by_default = false" in manifest
    assert "timeout_seconds = 1800" in manifest
    assert "contract_version = 1" in manifest
    assert "keep_run_recoverable" in manifest


def test_ai_learning_manifest_keeps_standalone_disabled_until_all_gates_pass():
    root = Path(__file__).resolve().parents[1]
    manifest = (root / "module.toml").read_text(encoding="utf-8")
    pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
    assert "standalone = false" in manifest
    assert "standalone = true" not in manifest
    assert 'entrypoint = "ai_learning.api.app:create_app"' in manifest
    assert 'authentication = "module_owned_loopback_peer_check"' in manifest
    assert "[optional_dependencies.ollama_embeddings]" in manifest
    assert "[optional_dependencies.playwright_browser]" in manifest
    assert "dependencies = []" in pyproject
    assert 'http = ["fastapi>=0.110,<1", "pydantic>=2,<3", "httpx2>=2,<3"]' in pyproject
    assert 'portable-ai-learning = "ai_learning.api.app:main"' in pyproject
