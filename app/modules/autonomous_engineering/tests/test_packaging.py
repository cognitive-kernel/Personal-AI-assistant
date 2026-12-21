import os
import subprocess
import sys
from pathlib import Path


def test_engineering_primitives_install_without_host(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--target", str(target), str(root)],
        check=True,
        capture_output=True,
        text=True,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    script = """
import sys
sys.path.insert(0, __TARGET__)
import engineering_module
assert engineering_module.EngineeringSettings
assert engineering_module.sanitize_workflow_log
assert engineering_module.build_status_payload
assert engineering_module.has_open_autonomous_pr
assert engineering_module.validate_owner_record
assert engineering_module.claim_pending_task_owner_unlocked
assert engineering_module.workflow_runs
assert engineering_module.verified_workflow_run
assert engineering_module.archive_task
assert engineering_module.restore_task
assert engineering_module.exclusive_file_lock
from engineering_module.infrastructure import (
    state, state_broker, state_broker_config, state_store, native_config,
    native_migration, native_recovery, checkpoint_lock, dispatch_lock,
    execution_lock ,
)
from engineering_module.adapters import native_runner, native_transport, state_broker_unix
from engineering_module.application import run_recovery
from engineering_module.scripts import (
    autonomous_engineering_checkpoint,
    autonomous_engineering_clear_queue,
    autonomous_engineering_codex_config,
    autonomous_engineering_codex_runner,
    autonomous_engineering_cycle,
    autonomous_engineering_pending_pr_recovery,
    autonomous_engineering_pending_pr_state,
    autonomous_engineering_progress,
    autonomous_engineering_pull_requests,
    autonomous_engineering_recovery,
    ensure_autonomous_state_broker_posix,
    autonomous_state_broker_service_posix,
)
assert state.exclusive_file_lock
from pathlib import Path
ui_assets = Path(engineering_module.__file__).parent / "assets" / "ui"
assert (ui_assets / "index.html").is_file()
assert (ui_assets / "autonomous-engineering.js").is_file()
assert (ui_assets / "autonomous-engineering.css").is_file()
assert not any(name == 'app' or name.startswith('app.') for name in sys.modules)
""".replace("__TARGET__", repr(str(target)))
    result = subprocess.run(
        [sys.executable, "-I", "-c", script],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_windows_state_scripts_are_included_in_the_package():
    from importlib.resources import files

    windows_scripts = files("engineering_module.scripts.windows")
    assert windows_scripts.joinpath("AutonomousEngineeringTaskState.psm1").is_file()
    assert windows_scripts.joinpath("persist_autonomous_manual_task.ps1").is_file()
    assert windows_scripts.joinpath("bin", "AutonomousStateBrokerService.exe").is_file()
    assert windows_scripts.joinpath("bin", "AutonomousStateBrokerService.exe.sha256").is_file()
    assert windows_scripts.joinpath("bin", "PersonalAIAssistant.StateBroker.exe").is_file()
    assert windows_scripts.joinpath("bin", "PersonalAIAssistant.StateBroker.exe.sha256").is_file()


def test_posix_broker_archive_builds_from_installed_package():
    import io
    import zipfile
    from importlib.resources import files

    from engineering_module.scripts.ensure_autonomous_state_broker_posix import _build_broker_archive

    service = Path(str(files("engineering_module.scripts").joinpath("ensure_autonomous_state_broker_posix.py")))
    payload = _build_broker_archive(service)
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        names = set(archive.namelist())
    assert "app/modules/autonomous_engineering/infrastructure/state_store.py" in names
    assert "app/modules/autonomous_engineering/infrastructure/native_config.py" in names
    assert "app/modules/autonomous_engineering/infrastructure/state_broker_config.py" in names
    assert "app/modules/autonomous_engineering/scripts/autonomous_state_broker_service_posix.py" in names
    assert "app/autonomous_engineering_state.py" not in names
    assert not any(name.startswith("app/host/") for name in names)


def test_autonomous_engineering_manifest_declares_verified_standalone_contract():
    root = Path(__file__).resolve().parents[1]
    manifest = (root / "module.toml").read_text(encoding="utf-8")
    assert 'standalone = true' in manifest
    assert 'standalone = false' not in manifest
    assert 'external = ["pydantic>=2", "psutil>=5.9", "platformdirs>=4.3,<5.0"]' in manifest
    assert 'owned = true' in manifest
    assert 'contract = "module-task-execution"' in manifest
