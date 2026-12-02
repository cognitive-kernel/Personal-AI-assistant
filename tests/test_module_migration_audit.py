from pathlib import Path

from scripts.module_migration.audit import (
    ImportVisitor, is_module_boundary_violation, owner_for_import, owner_for_path,
)


def test_from_app_import_expands_module_aliases_into_dependency_edges():
    import ast

    visitor = ImportVisitor()
    visitor.visit(ast.parse("from app import db, task_manager"))
    assert [item["name"] for item in visitor.imports] == ["app.db", "app.task_manager"]
    assert owner_for_import("app.db") == "storage"
    assert owner_for_import("app.task_manager") == "task_runtime"


def test_module_import_owners_are_resolved_without_shared_platform_fallback():
    assert owner_for_import("app.modules.chat.history") == "chat"
    assert owner_for_import("app.modules.learning.rubric") == "learning"
    assert owner_for_import("app.config") == "platform_adapters"



def test_module_packages_cannot_import_host_platform_or_sibling_modules():
    assert not is_module_boundary_violation(
        "app/modules/chat/history.py", "chat", "app.modules.chat.storage"
    )
    assert is_module_boundary_violation(
        "app/modules/chat/history.py", "chat", "app.chat_history"
    )
    assert is_module_boundary_violation(
        "app/modules/chat/history.py", "chat", "app.modules.learning.rubric"
    )
    assert is_module_boundary_violation(
        "app/modules/chat/history.py", "chat", "app.host.adapters.chat"
    )
    assert not is_module_boundary_violation(
        "app/host/adapters/chat.py", "chat", "app.modules.chat.history"
    )

def test_host_adapters_are_classified_as_host_composition_not_module_code():
    assert owner_for_path(Path("app/host/adapters/cloud_resources.py")) == "host"
    assert owner_for_import("app.host.adapters.cloud_resources") == "host"
