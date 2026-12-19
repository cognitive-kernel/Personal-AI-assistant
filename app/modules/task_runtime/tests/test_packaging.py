import os
import subprocess
import sys
from pathlib import Path


def test_task_runtime_contracts_install_without_host_or_optional_dependencies(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    subprocess.run(
        [
            sys.executable, "-m", "pip", "install", "--no-deps",
            "--target", str(target), str(root),
        ],
        check=True, capture_output=True, text=True,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["TASK_RUNTIME_DB_PATH"] = str(tmp_path / "standalone-task-runtime.sqlite3")
    script = """
import importlib.util
import os
import sys
os.environ["TASK_RUNTIME_DB_PATH"] = __DB_PATH__
sys.path.insert(0, __TARGET__)
from importlib.metadata import distribution
dist = distribution("portable-task-runtime-contracts")
assert any(
    entry.name == "task-runtime"
    and entry.value == "task_runtime.__main__:main"
    for entry in dist.entry_points
)
assert any(
    entry.name == "task-runtime-supervisor"
    and entry.value == "task_runtime.scripts.supervisor:main"
    for entry in dist.entry_points
)
for optional in ("fastapi", "pydantic", "uvicorn"):
    assert importlib.util.find_spec(optional) is None, optional
import task_runtime.api
from task_runtime.scripts.supervisor import SupervisorConfig
supervisor_config = SupervisorConfig()
assert supervisor_config.health_url == "http://127.0.0.1:8081/api/tasks/health"
from task_runtime import (
    initialize_task_store, create_task, claim_next_task, complete_task,
    get_task, list_task_events, mutation_guard, TaskWorker,
)
initialize_task_store()
created = create_task("package.smoke", {"ok": True})
claimed = claim_next_task("isolated-worker", lease_seconds=30)
assert claimed and claimed["id"] == created["id"]
complete_task(
    created["id"], "isolated-worker", {"done": True},
    lease_epoch=claimed["lease_epoch"],
)
assert get_task(created["id"])["result"] == {"done": True}
guarded = create_task("package.guard", {"resource": "alpha"})
owner = claim_next_task("isolated-worker", lease_seconds=30)
with mutation_guard(
    task_id=guarded["id"], worker_id="isolated-worker",
    lease_epoch=owner["lease_epoch"], expected_task_type="package.guard",
    expected_payload={"resource": "alpha"},
) as assert_current:
    assert assert_current()["status"] == "running"
assert [event["event_type"] for event in list_task_events(created["id"])["events"]] == [
    "status_changed", "status_changed", "created"
]
job = create_task("package.worker", {"value": 9})
worker = TaskWorker(
    "isolated-worker",
    {"package.worker": lambda payload, checkpoint, context: {
        "value": payload["value"], "owned": context.assert_current() is None
    }},
    lease_seconds=30,
)
assert worker.run_once() is True
assert get_task(job["id"])["result"] == {"value": 9, "owned": True}
assert not any(name == "app" or name.startswith("app.") for name in sys.modules)
""".replace("__TARGET__", repr(str(target))).replace("__DB_PATH__", repr(str(tmp_path / "isolated-runtime.sqlite3")))
    subprocess.run(
        [sys.executable, "-I", "-S", "-c", script],
        check=True, capture_output=True, text=True, env=env,
    )
