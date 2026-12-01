from scripts.module_migration.audit import ImportVisitor, owner_for_import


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
