import app.modules.task_runtime as task_runtime


def test_task_runtime_public_package_exports_host_composition_contracts():
    assert callable(task_runtime.initialize_task_store)
    assert callable(task_runtime.create_task)
    assert callable(task_runtime.get_task)
    assert callable(task_runtime._owned_running_task)
    assert callable(task_runtime.TaskHandler)
    assert callable(task_runtime.database.database_path)
    assert callable(task_runtime.worker.TaskWorker)
