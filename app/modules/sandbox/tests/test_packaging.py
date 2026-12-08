import os
import subprocess
import sys
from pathlib import Path


def _install(module_root: Path, target: Path, extra: str | None = None) -> None:
    target.mkdir()
    requirement = f".[{extra}]" if extra else str(module_root)
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--target", str(target), requirement],
        cwd=module_root if extra else None,
        check=True,
        capture_output=True,
        text=True,
    )


def test_sandbox_core_installs_without_host_or_http_dependencies(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "core-target"
    _install(root, target)
    database = tmp_path / "sandbox.sqlite3"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    for name in ("SANDBOX_ENABLED", "SANDBOX_DOCKER_EXECUTABLE", "SANDBOX_PYTHON_IMAGE"):
        env.pop(name, None)
    env["SANDBOX_DB_PATH"] = str(database)
    probe = (
        "import sys, importlib.util; "
        f"sys.path.insert(0, {str(target)!r}); "
        "import sandbox_runner; "
        "assert callable(sandbox_runner.run_python) and callable(sandbox_runner.run_language); "
        "assert callable(sandbox_runner.handler_from_environment); "
        "assert sandbox_runner.handler_from_environment() is None; "
        "assert sandbox_runner.get_consent()['enabled'] is False; "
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


def test_http_extra_exposes_versioned_route_factory(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "http-target"
    _install(root, target, "http")
    probe = (
        "import sys; "
        f"sys.path.insert(0, {str(target)!r}); "
        "from sandbox_runner.api.routes import create_router; "
        "router = create_router(); "
        "assert any(route.path == '/api/sandbox/run' for route in router.routes)"
    )
    subprocess.run(
        [sys.executable, "-I", "-S", "-c", probe],
        check=True,
        capture_output=True,
        text=True,
    )


def test_server_extra_exposes_loopback_app_and_console_entrypoint(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "server-target"
    _install(root, target, "server")
    probe = (
        "import sys; "
        f"sys.path.insert(0, {str(target)!r}); "
        "from importlib.metadata import distribution; "
        "entries = distribution('portable-sandbox-runner').entry_points; "
        "assert any(entry.group == 'console_scripts' and entry.name == 'sandbox-server' for entry in entries); "
        "from sandbox_runner.api.app import create_app; "
        "paths = {route.path for route in create_app().routes}; "
        "assert '/healthz' in paths and '/api/sandbox/consent' in paths"
    )
    subprocess.run(
        [sys.executable, "-I", "-S", "-c", probe],
        check=True,
        capture_output=True,
        text=True,
    )
