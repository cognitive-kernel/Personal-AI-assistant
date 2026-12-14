from pathlib import Path

from app.modules.learning.application import task_lifecycle


class _TaskRuntime:
    TERMINAL_STATUSES = {"completed", "failed", "cancelled"}

    def __init__(self):
        self.created = []

    def get_task_by_dedupe_key(self, _key):
        return None

    def create_task(self, task_type, payload, **kwargs):
        self.created.append((task_type, payload, kwargs))
        return {"id": 71, "status": "queued", "task_type": task_type, "payload": payload}


def test_learning_task_enqueue_uses_explicit_runtime_port():
    runtime = _TaskRuntime()
    result = task_lifecycle.enqueue_learning_task(
        9,
        task_runtime=runtime,
        learning_connection=lambda: None,
    )
    assert result["id"] == 71
    assert runtime.created[0][0] == "learning.run_job"
    assert runtime.created[0][1] == {"job_id": 9}
    assert runtime.created[0][2]["dedupe_key"] == "learning-job:9"


def test_learning_task_lifecycle_implementation_has_no_host_or_cross_module_imports():
    import ast

    source = Path(__file__).parents[1] / "application" / "task_lifecycle.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module)
    assert not [name for name in imported if name == "app" or name.startswith("app.")]
