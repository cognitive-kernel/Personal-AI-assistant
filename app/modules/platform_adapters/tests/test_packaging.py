import os
import subprocess
import sys
from pathlib import Path


def test_platform_adapters_install_without_host_and_initialize_private_database(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    database = tmp_path / "platform-adapters.sqlite3"
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--target", str(target), str(root)],
        check=True, capture_output=True, text=True,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PLATFORM_ADAPTERS_DB_PATH"] = str(database)
    probe = (
        "import sys; sys.path.insert(0, r'%s'); "
        "import platform_module; "
        "platform_module.hardware.detect_gpu = lambda: {'gpu_available': False}; "
        "hardware = platform_module.detect_hardware(); "
        "assert isinstance(hardware, dict) and hardware['logical_cpu_count'] >= 1; "
        "assert isinstance(platform_module.windows_powershell_candidates(), list); "
        "assert platform_module.hardware.psutil is None; "
        "from platform_module.database import initialize_store, connect; "
        "initialize_store(); db = connect(); "
        "assert db.execute('SELECT COUNT(*) FROM module_schema_migrations').fetchone()[0] == 0; "
        "db.close()"
    ) % target
    subprocess.run(
        [sys.executable, "-I", "-S", "-c", probe],
        check=True, capture_output=True, text=True, env=env,
    )
    assert database.is_file()


def test_platform_adapters_manifest_declares_standalone_after_all_acceptance_gates_pass():
    root = Path(__file__).resolve().parents[1]
    manifest = (root / "module.toml").read_text(encoding="utf-8")
    pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
    assert "standalone = true" in manifest
    assert "standalone = false" not in manifest
    assert "external = []" in manifest
    assert "schema_version = 0" in manifest
    assert "[optional_dependencies.psutil]" in manifest
    assert "enabled_by_default = false" in manifest
    assert "resource_guard_fails_closed" in manifest
    assert "contract_version = 1" in manifest
    assert 'platform-adapters = "platform_module.cli:main"' in pyproject
    assert 'metrics = ["psutil>=5.9,<8"]' in pyproject
    assert 'test = ["pytest>=8,<9"]' in pyproject
