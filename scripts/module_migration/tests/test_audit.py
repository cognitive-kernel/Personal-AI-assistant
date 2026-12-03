from pathlib import Path

from scripts.module_migration.audit import (
    ImportVisitor, is_module_boundary_violation, module_ui_boundary_report,
    owner_for_import, owner_for_path,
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



def test_module_ui_boundary_report_rejects_sibling_module_assets_and_api(tmp_path):
    modules = tmp_path / "app" / "modules"
    learning_ui = modules / "learning" / "assets" / "ui"
    learning_ui.mkdir(parents=True)
    (modules / "chat" / "assets" / "ui").mkdir(parents=True)
    (learning_ui / "index.html").write_text(
        '<script src="../../../chat/assets/ui/chat.js"></script>',
        encoding="utf-8",
    )
    (learning_ui / "learning.js").write_text(
        'fetch("/api/chat/conversations");',
        encoding="utf-8",
    )

    files, violations = module_ui_boundary_report(tmp_path)

    assert len(files) == 2
    assert {item["target_module"] for item in violations} == {"chat"}


def test_module_ui_boundary_report_allows_own_assets_and_api(tmp_path):
    modules = tmp_path / "app" / "modules"
    learning_ui = modules / "learning" / "assets" / "ui"
    learning_ui.mkdir(parents=True)
    (learning_ui / "index.html").write_text(
        '<script src="./learning.js"></script>',
        encoding="utf-8",
    )
    (learning_ui / "learning.js").write_text(
        'fetch("/api/learning/jobs");',
        encoding="utf-8",
    )

    files, violations = module_ui_boundary_report(tmp_path)

    assert len(files) == 2
    assert violations == []
