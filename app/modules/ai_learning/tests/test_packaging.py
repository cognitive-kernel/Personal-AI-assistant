import os
import subprocess
import sys
from pathlib import Path


def test_package_installs_and_imports_without_host_sources(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "site"
    database = tmp_path / "standalone-ai-learning.sqlite3"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--target", str(target), str(module_root)],
        check=True, capture_output=True, text=True, env=env,
    )
    installed_package = target / "ai_learning"
    assert (installed_package / "assets" / "dashboard" / "index.html").is_file()
    assert (installed_package / "assets" / "dashboard" / "app.js").is_file()
    assert (installed_package / "assets" / "browser_extension" / "manifest.json").is_file()
    probe = subprocess.run(
        [
            sys.executable, "-I", "-c",
            f"import sys; sys.path.insert(0, {str(target)!r}); "
            "import ai_learning; from ai_learning import service, browser_automation, routes, ui, integration; from ai_learning.api.app import create_app; assert callable(create_app); "
            "from ai_learning.infrastructure.database import initialize_store; "
            "assert callable(service.create_course); assert callable(service.configure_runtime); assert callable(browser_automation.start_outline) and callable(browser_automation.start_lesson_run); assert routes.router is not None; assert callable(ui.learning_dashboard); assert callable(integration.retrieve_context); "
            "initialize_store(); print(ai_learning.normalize_text('آزمون'))",
        ],
        check=True, capture_output=True, text=True,
        env={**env, "AI_LEARNING_DB_PATH": str(database)},
    )
    assert probe.stdout.strip() == "آزمون"
    assert database.is_file()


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
    assert "standalone = false" in manifest
    assert "standalone = true" not in manifest
    assert "entrypoint = \"ai_learning.api.app:create_app\"" in manifest
    assert "authentication = \"module_owned_loopback_peer_check\"" in manifest
    assert "[optional_dependencies.ollama_embeddings]" in manifest
    assert "[optional_dependencies.playwright_browser]" in manifest
