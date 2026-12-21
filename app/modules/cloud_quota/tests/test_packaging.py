from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def _install(module_root: Path, target: Path, extra: str | None = None) -> None:
    target.mkdir()
    requirement = f".[{extra}]" if extra else str(module_root)
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--no-deps", "--target", str(target), requirement]
        if extra is None
        else [sys.executable, "-m", "pip", "install", "--target", str(target), requirement],
        cwd=module_root if extra else None,
        check=True,
        capture_output=True,
        text=True,
    )


def test_cloud_quota_core_installs_without_host_or_http_dependencies(tmp_path: Path) -> None:
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "core-target"
    _install(module_root, target)
    database = tmp_path / "cloud-quota.sqlite3"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["CLOUD_QUOTA_DB_PATH"] = str(database)
    probe = (
        "import importlib.util, sys; "
        f"sys.path.insert(0, {str(target)!r}); "
        "import cloud_quota; "
        "from cloud_quota import provider_store; "
        "assert callable(cloud_quota.parse_quota_csv) and callable(cloud_quota.parse_limits_json); "
        "provider_store.initialize_store(); "
        "assert provider_store.get_provider_consent()['enabled'] is False; "
        "assert provider_store.get_oci_limit_consent()['enabled'] is False; "
        "assert not any(name == 'app' or name.startswith('app.') for name in sys.modules); "
        "assert all(importlib.util.find_spec(name) is None for name in ('fastapi','pydantic','uvicorn','httpx'))"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-c", probe],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, f"core smoke stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    assert database.is_file()


def test_http_extra_exposes_host_free_api_factory(tmp_path: Path) -> None:
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "http-target"
    _install(module_root, target, "http")
    probe = (
        "import sys; "
        f"sys.path.insert(0, {str(target)!r}); "
        "from cloud_quota.api.routes import create_router; "
        "from cloud_quota.api.app import create_app; "
        "assert callable(create_router); "
        "assert '/healthz' in create_app().openapi()['paths']"
    )
    subprocess.run(
        [sys.executable, "-I", "-S", "-c", probe],
        check=True,
        capture_output=True,
        text=True,
    )


def test_server_extra_exposes_loopback_server_entrypoint(tmp_path: Path) -> None:
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "server-target"
    _install(module_root, target, "server")
    probe = (
        "import sys; "
        f"sys.path.insert(0, {str(target)!r}); "
        "from importlib.metadata import distribution; "
        "entries = distribution('portable-cloud-quota-module').entry_points; "
        "assert any(entry.group == 'console_scripts' and entry.name == 'portable-cloud-quota' for entry in entries); "
        "from cloud_quota.api.app import create_app; "
        "assert '/api/cloud-resources/kaggle-quota' in create_app().openapi()['paths']"
    )
    subprocess.run(
        [sys.executable, "-I", "-S", "-c", probe],
        check=True,
        capture_output=True,
        text=True,
    )


def test_cloud_quota_manifest_declares_standalone_after_all_acceptance_gates_pass():
    manifest = (Path(__file__).resolve().parents[1] / "module.toml").read_text(encoding="utf-8")
    pyproject = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    assert "standalone = true" in manifest
    assert "standalone = false" not in manifest
    assert "external = []" in manifest
    assert "[optional_dependencies.kaggle_cli]" in manifest
    assert "[optional_dependencies.oci_cli]" in manifest
    assert 'authentication = "module_owned_loopback_peer_and_optional_bearer"' in manifest
    assert "dependencies = []" in pyproject
    assert 'http = ["fastapi>=0.110,<1", "pydantic>=2,<3"]' in pyproject
    assert 'test = ["pytest>=8,<10", "fastapi>=0.110,<1", "pydantic>=2,<3", "uvicorn[standard]>=0.27,<1", "httpx2>=2,<3"]' in pyproject
    assert 'portable-cloud-quota = "cloud_quota.api.app:main"' in pyproject
