from app.modules.sandbox import (
    SANDBOX_LANGUAGE_TASK_TYPE,
    SANDBOX_TASK_TYPE,
    cleanup_terminal_containers,
    handler_from_environment,
)


def test_sandbox_task_contract_is_exported_from_package_api():
    assert SANDBOX_TASK_TYPE
    assert SANDBOX_LANGUAGE_TASK_TYPE
    assert callable(cleanup_terminal_containers)
    assert callable(handler_from_environment)
