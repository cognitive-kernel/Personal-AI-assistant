import scripts.module_migration.audit as audit_module


def test_audit_output_path_supports_absolute_paths_outside_repository(tmp_path):
    destination = tmp_path / "artifacts" / "module-isolation-audit.json"

    resolved = audit_module.resolve_output_path(str(destination))

    assert resolved == destination.resolve()
    assert audit_module.display_output_path(resolved) == str(destination.resolve())


def test_audit_output_path_resolves_relative_paths_from_repository_root(tmp_path):
    destination = audit_module.resolve_output_path("artifacts/audit.json", root=tmp_path)

    assert destination == (tmp_path / "artifacts" / "audit.json").resolve()
    assert audit_module.display_output_path(destination, root=tmp_path) == "artifacts/audit.json"
from pathlib import Path

from scripts.module_migration.audit import (
    ImportVisitor, is_module_boundary_violation, module_ui_boundary_report, standalone_claim_violations_fn,
    owner_for_import, owner_for_path, parse_tracked_paths, host_domain_logic_candidates,
)


def test_from_app_import_expands_module_aliases_into_dependency_edges():
    import ast

    visitor = ImportVisitor()
    visitor.visit(ast.parse("from app import db, task_manager"))
    assert [item["name"] for item in visitor.imports] == ["app.db", "app.task_manager"]
    assert owner_for_import("app.db") == "host"
    assert owner_for_import("app.task_manager") == "host"


def test_relative_from_package_import_expands_each_imported_module():
    import ast

    visitor = ImportVisitor()
    visitor.visit(ast.parse("from . import db, experience, learning"))
    assert [item["name"] for item in visitor.imports] == [".db", ".experience", ".learning"]
    assert [owner_for_import("app." + item["name"][1:]) for item in visitor.imports] == [
        "host", "host", "host",
    ]


def test_relative_wildcard_import_is_reported_as_dynamic():
    import ast

    visitor = ImportVisitor()
    visitor.visit(ast.parse("from . import *"))
    assert visitor.imports == []
    assert visitor.dynamic == [{"call": "wildcard_from_import", "line": 1}]


def test_module_import_owners_are_resolved_without_shared_platform_fallback():
    assert owner_for_import("app.modules.chat.history") == "chat"
    assert owner_for_import("app.modules.learning.rubric") == "learning"
    assert owner_for_import("app.config") == "host"


def test_modules_namespace_initializer_is_host_owned():
    assert owner_for_path(Path("app/modules/__init__.py")) == "host"
    assert owner_for_import("app.modules") == "host"


def test_module_directory_discovery_ignores_python_cache_directories(tmp_path):
    modules = tmp_path / "app" / "modules"
    (modules / "learning").mkdir(parents=True)
    (modules / "__pycache__").mkdir()
    (modules / ".cache").mkdir()

    assert [path.name for path in audit_module._module_dirs(tmp_path)] == ["learning"]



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
    assert "app/host/adapters/sandbox_routes.py" in audit_module.HOST_COMPOSITION_ADAPTERS


def test_host_domain_implementations_are_reported_even_when_path_owner_is_host():
    candidates = host_domain_logic_candidates()
    by_path = {item["path"]: item for item in candidates}
    for legacy_path, (_, destination, _) in audit_module.HOST_DOMAIN_LOGIC_MIGRATIONS.items():
        assert not (audit_module.ROOT / legacy_path).is_file()
        assert (audit_module.ROOT / destination).is_file()
        assert legacy_path not in by_path
    assert "app/host/adapters/learning/curriculum_tasks.py" not in by_path
    assert owner_for_path(Path("app/modules/learning/application/curriculum_tasks.py")) == "learning"
    assert "app/host/adapters/knowledge/lifecycle.py" not in by_path
    assert "app/host/adapters/knowledge/lifecycle.py" in audit_module.HOST_COMPOSITION_ADAPTERS
    assert "app/host/adapters/learning/capabilities.py" in audit_module.HOST_COMPOSITION_ADAPTERS
    assert "app/host/adapters/learning/candidate_routes.py" not in by_path
    assert "app/host/adapters/learning/candidate_routes.py" in audit_module.HOST_COMPOSITION_ADAPTERS
    assert "app/host/adapters/learning/chat_candidates.py" in audit_module.HOST_COMPOSITION_ADAPTERS
    assert "app/host/adapters/learning/review_routes.py" not in by_path
    assert "app/host/adapters/learning/review_routes.py" in audit_module.HOST_COMPOSITION_ADAPTERS
    assert "app/host/adapters/learning/learning_tasks.py" not in by_path
    assert "app/host/adapters/learning/learning_tasks.py" in audit_module.HOST_COMPOSITION_ADAPTERS
    assert "app/host/adapters/learning/review_tasks.py" not in by_path
    assert "app/host/adapters/learning/review_tasks.py" in audit_module.HOST_COMPOSITION_ADAPTERS
    assert "app/host/adapters/knowledge/verification_tasks.py" not in by_path
    assert "app/host/adapters/research/chat.py" not in by_path
    assert "app/host/adapters/research/chat.py" in audit_module.HOST_COMPOSITION_ADAPTERS
    assert "app/host/adapters/autonomous_engineering/router.py" not in by_path
    assert "app/host/adapters/autonomous_engineering/router.py" in audit_module.HOST_COMPOSITION_ADAPTERS
    assert "app/host/adapters/learning/curriculum_evolution.py" not in by_path
    assert "app/host/adapters/learning/recommendations.py" not in by_path
    assert "app/host/adapters/learning/browser_learning.py" not in by_path
    assert "app/host/adapters/learning/spaced_repetition.py" not in by_path
    assert "app/host/adapters/learning/durable_budget.py" not in by_path
    assert "app/host/adapters/learning/candidate_channels.py" not in by_path


def test_legacy_module_implementations_are_not_hidden_by_host_manifest_entries():
    # The task handler is now a Host adapter; the remaining review-channel
    # implementation stays visible as Learning-owned until it is migrated.
    assert owner_for_path(Path("app/learning_tasks.py")) == "host"
    assert owner_for_import("app.learning_tasks") == "host"
    assert owner_for_path(Path("app/host/adapters/learning/learning_tasks.py")) == "host"
    assert owner_for_path(Path("app/learning_review_channels.py")) == "host"
    assert owner_for_path(Path("app/modules/learning/application/review_channels.py")) == "learning"
    assert owner_for_path(Path("app/learning_knowledge_graph.py")) == "host"
    assert owner_for_path(Path("app/modules/learning/application/knowledge_graph.py")) == "learning"
    assert owner_for_path(Path("app/learning_source_sync.py")) == "host"
    assert owner_for_path(Path("app/modules/learning/application/source_sync.py")) == "learning"
    assert owner_for_path(Path("app/learning_practical.py")) == "host"
    assert owner_for_path(Path("app/modules/learning/application/practical.py")) == "learning"
    assert owner_for_path(Path("app/modules/learning/application/capabilities.py")) == "learning"
    assert owner_for_path(Path("app/learning_capabilities.py")) == "host"


def test_thin_root_compatibility_facades_remain_host_owned():
    assert owner_for_path(Path("app/learning.py")) == "host"
    assert owner_for_import("app.learning") == "host"

def test_assessment_review_is_a_host_composition_adapter():
    assert owner_for_path(Path("app/assessment_review.py")) == "host"
    assert owner_for_import("app.assessment_review") == "host"

    assert owner_for_path(Path("app/experience.py")) == "host"
    assert owner_for_import("app.experience") == "host"
    assert owner_for_path(Path("app/ollama.py")) == "host"
    assert owner_for_import("app.ollama") == "host"
    assert owner_for_path(Path("app/programming_routes.py")) == "host"
    assert owner_for_import("app.programming_routes") == "host"
    assert owner_for_path(Path("app/task_manager.py")) == "host"
    assert owner_for_import("app.task_manager") == "host"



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

def test_legacy_module_to_host_edges_are_reported_separately(tmp_path):
    modules = tmp_path / "app" / "modules"
    (modules / "learning").mkdir(parents=True)
    (modules / "research").mkdir()

    edges = [
        {
            "source": "app/learning_service.py",
            "source_owner": "learning",
            "target_owner": "host",
        },
        {
            "source": "app/modules/learning/service.py",
            "source_owner": "learning",
            "target_owner": "host",
        },
        {
            "source": "app/research_service.py",
            "source_owner": "research",
            "target_owner": "knowledge",
        },
        {
            "source": "app/main.py",
            "source_owner": "host",
            "target_owner": "learning",
        },
    ]

    result = audit_module.legacy_module_to_host_edges_fn(edges, tmp_path)

    assert [edge["source"] for edge in result] == ["app/learning_service.py"]


def test_explicit_ownership_manifest_resolves_reviewed_files(monkeypatch):
    from scripts.module_migration import audit

    monkeypatch.setattr(
        audit, "EXPLICIT_OWNERS",
        {"app/main.py": "host", "app/learning_service.py": "learning"},
    )
    assert audit.owner_for_path(Path("app/main.py")) == "host"
    assert audit.owner_for_path(Path("app/learning_service.py")) == "learning"


def test_explicit_ownership_validation_rejects_unknown_owner_and_missing_file(tmp_path):
    from scripts.module_migration.audit import validate_explicit_owners

    modules = tmp_path / "app" / "modules"
    (modules / "learning").mkdir(parents=True)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "known.py").write_text("pass\n", encoding="utf-8")

    errors = validate_explicit_owners(
        tmp_path,
        {
            "tests/known.py": "learning",
            "tests/missing.py": "learning",
            "tests/unknown.py": "not-a-module",
            "../outside.py": "host",
        },
    )

    assert {item["error"] for item in errors} == {
        "owned path does not exist",
        "unknown owner: not-a-module",
        "ownership path must be normalized and remain inside repository",
    }


def test_explicit_ownership_validation_accepts_host_owned_files(tmp_path):
    from scripts.module_migration.audit import validate_explicit_owners

    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "main.py").write_text("pass\n", encoding="utf-8")
    assert validate_explicit_owners(tmp_path, {"app/main.py": "host"}) == []


def test_tracked_file_inventory_splits_git_nul_delimited_paths():
    assert parse_tracked_paths(
        b"app/main.py\0app/modules/chat/module.toml\0"
    ) == ["app/main.py", "app/modules/chat/module.toml"]



def test_standalone_true_is_rejected_when_owned_files_remain_outside_package(tmp_path):
    module = tmp_path / "app" / "modules" / "demo"
    module.mkdir(parents=True)
    (module / "module.toml").write_text(
        '[module]\nname = "demo"\nstandalone = true\n',
        encoding="utf-8",
    )
    inventory = [
        {"path": "app/modules/demo/module.toml", "owner": "demo"},
        {"path": "app/demo_legacy.py", "owner": "demo"},
    ]

    violations = standalone_claim_violations_fn(inventory, tmp_path)

    assert len(violations) == 1
    assert violations[0]["module"] == "demo"
    assert violations[0]["outside_file_count"] == 1


def test_standalone_false_is_allowed_while_owned_files_remain_outside_package(tmp_path):
    module = tmp_path / "app" / "modules" / "demo"
    module.mkdir(parents=True)
    (module / "module.toml").write_text(
        '[module]\nname = "demo"\nstandalone = false\n',
        encoding="utf-8",
    )
    inventory = [{"path": "app/demo_legacy.py", "owner": "demo"}]

    assert standalone_claim_violations_fn(inventory, tmp_path) == []



def test_owner_for_import_prefers_explicit_legacy_facade_ownership(monkeypatch):
    monkeypatch.setattr(
        audit_module,
        "EXPLICIT_OWNERS",
        {
            "app/db.py": "host",
            "app/task_worker.py": "host",
            "app/learning_candidates.py": "learning",
        },
    )

    assert audit_module.owner_for_import("app.db") == "host"
    assert audit_module.owner_for_import("app.task_worker") == "host"
    assert audit_module.owner_for_import("app.learning_candidates") == "learning"


def test_root_tests_and_scripts_respect_explicit_module_ownership():
    assert owner_for_path(Path("tests/test_learning_escalations.py")) == "host"
    assert owner_for_path(Path("tests/test_autonomous_engineering_cycle.py")) == "host"
    assert owner_for_path(Path("tests/test_autonomous_engineering_windows_portability.py")) == "host"
    assert owner_for_path(Path("tests/test_chat_feedback_ui.py")) == "host"
    assert owner_for_path(Path("tests/test_cloud_resource_planner_ui.py")) == "host"
    assert owner_for_path(Path("tests/test_cloud_resource_ui.py")) == "host"
    assert owner_for_path(Path("tests/test_experience_ui.py")) == "host"
    assert owner_for_path(Path("tests/test_learning_task_runtime_http.py")) == "host"
    assert owner_for_path(Path("tests/test_research_ui.py")) == "host"
    assert owner_for_path(Path("tests/test_sandbox_ui.py")) == "host"
    assert owner_for_path(Path("tests/fixtures/learning_oracles_golden_v1.json")) == "learning"
    assert owner_for_path(Path("scripts/benchmark_ollama_runtime.py")) == "host"
    assert owner_for_path(Path("scripts/evaluate_learning_acceptance.py")) == "host"
    assert owner_for_path(Path("scripts/check_markdown_links.py")) == "host"
    assert owner_for_path(Path("scripts/autonomous_engineering_cycle.py")) == "host"
    assert owner_for_path(Path("scripts/evaluate_learning_oracles.py")) == "host"
    assert owner_for_path(Path("app/modules/learning/scripts/evaluate_learning_oracles.py")) == "learning"
    assert owner_for_path(Path("app/modules/knowledge/benchmarks/v1/factual_semantic_review_golden.json")) == "knowledge"
    assert owner_for_path(Path("tests/test_autonomous_engineering_native_runner.py")) == "host"
    assert owner_for_path(Path("tests/test_core.py")) == "host"
    assert owner_for_path(Path("app/modules/learning/tests/test_learning_escalations.py")) == "learning"
    assert owner_for_path(Path("app/modules/autonomous_engineering/tests/test_autonomous_runner_provisioning.py")) == "autonomous_engineering"
    assert owner_for_path(Path("app/modules/learning/scripts/evaluate_learning_acceptance.py")) == "learning"


def test_dynamic_import_visitor_records_literal_module_targets():
    import ast

    visitor = ImportVisitor()
    visitor.visit(ast.parse('importlib.import_module("app.modules.chat.history")'))
    assert visitor.dynamic == [{
        "call": "import_module",
        "line": 1,
        "target_expression": "'app.modules.chat.history'",
        "target": "app.modules.chat.history",
    }]


def test_dynamic_file_loader_records_literal_path():
    import ast

    visitor = ImportVisitor()
    visitor.visit(ast.parse('importlib.util.spec_from_file_location("probe", "app/modules/chat/probe.py")'))
    assert visitor.dynamic == [{
        "call": "spec_from_file_location",
        "line": 1,
        "target_expression": "'probe'",
        "target": "probe",
        "file_path_expression": "'app/modules/chat/probe.py'",
        "file_path": "app/modules/chat/probe.py",
    }]


def test_autonomous_engineering_lazy_exports_are_the_only_reviewed_unresolved_dynamic_import():
    from scripts.module_migration.audit import DYNAMIC_IMPORT_ALLOWLIST

    assert "app/modules/autonomous_engineering/__init__.py" in DYNAMIC_IMPORT_ALLOWLIST


def test_research_public_api_lazy_exports_are_fixed_relative_package_imports():
    from app.modules.research.api import _EXPORTS
    from scripts.module_migration.audit import DYNAMIC_IMPORT_ALLOWLIST

    assert "app/modules/research/api/__init__.py" in DYNAMIC_IMPORT_ALLOWLIST
    assert _EXPORTS
    assert all(
        isinstance(target, tuple)
        and len(target) == 2
        and isinstance(target[0], str)
        and target[0].startswith(".")
        for target in _EXPORTS.values()
    )


def test_dynamic_file_loader_preserves_unresolved_path_expression():
    import ast

    visitor = ImportVisitor()
    visitor.visit(ast.parse('importlib.util.spec_from_file_location("probe", str(module_path))'))
    assert visitor.dynamic == [{
        "call": "spec_from_file_location",
        "line": 1,
        "target_expression": "'probe'",
        "target": "probe",
        "file_path_expression": "str(module_path)",
    }]


def test_host_module_coupling_is_reported_until_moved_to_external_contracts():
    host_candidates = {
        item["path"] for item in audit_module.host_internal_coupling_candidates()
    }
    assert host_candidates == {
        "app/main.py",
        "app/host/adapters/learning/learning_tasks.py",
        "app/host/adapters/learning/review_tasks.py",
        "app/host/adapters/learning/curriculum_tasks.py",
        "app/host/adapters/learning/knowledge_graph_tasks.py",
        "app/host/adapters/knowledge/lifecycle_tasks.py",
        "app/host/adapters/knowledge/verification_tasks.py",
        "app/host/adapters/sandbox_tasks.py",
    }
    assert "app/host/adapters/learning/candidate_routes.py" not in host_candidates
    assert "app/host/adapters/learning/chat_candidates.py" not in host_candidates
    assert "app/host/adapters/learning/capabilities.py" not in host_candidates
    assert "app/host/adapters/knowledge/lifecycle.py" not in host_candidates
    assert "app/host/adapters/learning/service.py" not in host_candidates

    module_candidates = {
        item["path"] for item in audit_module.module_host_port_candidates()
    }
    assert module_candidates == set()


def test_no_module_manifest_declares_host_port_transport():
    assert audit_module.module_host_port_dependencies() == []


def test_host_imports_into_module_internals_are_detected_but_public_api_is_allowed():
    edges = [
        {
            "source": "app/host/adapters/learning/service.py",
            "source_owner": "host",
            "resolved_target": "app.modules.learning.application.learning_service",
            "line": 10,
            "kind": "from",
        },
        {
            "source": "app/host/adapters/learning/routes.py",
            "source_owner": "host",
            "resolved_target": "app.modules.learning.api.routes",
            "line": 11,
            "kind": "from",
        },
        {
            "source": "tests/test_learning.py",
            "source_owner": "host",
            "resolved_target": "app.modules.learning.application.learning_service",
            "line": 12,
            "kind": "from",
        },
    ]
    detected = audit_module.host_internal_module_import_edges(edges)
    assert len(detected) == 1
    assert detected[0]["source"] == "app/host/adapters/learning/service.py"
    assert detected[0]["module"] == "learning"


def test_standalone_documentation_claim_must_match_manifest(tmp_path):
    module_dir = tmp_path / "app" / "modules" / "sample"
    module_dir.mkdir(parents=True)
    (module_dir / "module.toml").write_text(
        """[module]
name = "sample"
standalone = false
""",
        encoding="utf-8",
    )
    (module_dir / "README.md").write_text(
        "> **Release status:** `standalone = true`.",
        encoding="utf-8",
    )
    mismatches = audit_module.standalone_documentation_mismatches(tmp_path)
    assert mismatches == [{
        "module": "sample",
        "path": "app/modules/sample/README.md",
        "manifest_standalone": "false",
        "readme_standalone": "true",
    }]


def test_audit_gate_blocks_host_runtime_coupling_and_optional_host_ports():
    report = {
        "host_internal_module_import_edge_count": 3,
        "host_internal_coupling_candidate_count": 8,
        "module_host_port_candidate_count": 1,
        "module_host_port_dependency_count": 1,
        "standalone_documentation_mismatch_count": 1,
    }
    blockers = audit_module.audit_gate_blockers(report)
    assert blockers == [
        {"metric": "host_internal_module_import_edges", "count": 3},
        {"metric": "host_internal_coupling_candidates", "count": 8},
        {"metric": "module_host_port_candidates", "count": 1},
        {"metric": "module_host_port_dependencies", "count": 1},
        {"metric": "standalone_documentation_mismatches", "count": 1},
    ]


def test_audit_gate_passes_when_all_acceptance_blockers_are_zero():
    assert audit_module.audit_gate_blockers({}) == []



def test_learning_review_routes_are_a_public_module_mount_not_host_composition():
    candidates = audit_module.host_internal_coupling_candidates()
    assert "app/host/adapters/learning/review_routes.py" not in {
        item["path"] for item in candidates
    }
    assert "app/host/adapters/learning/review_routes.py" in audit_module.HOST_COMPOSITION_ADAPTERS


def test_learning_review_task_bridge_is_still_in_process_host_composition():
    from pathlib import Path
    import ast

    path = audit_module.ROOT / "app/host/adapters/learning/review_tasks.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
    from_imports = {
        node.module: {alias.name for alias in node.names}
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
    }
    assert from_imports.get("modules.learning.api") == {"review_tasks"}
    assert "task_worker" in from_imports
    assert not any(
        name.startswith("modules.") and name != "modules.learning.api"
        for name in from_imports
    )
    assert not any(
        name.startswith("sandbox") or name.startswith("learning_")
        for name in from_imports
    )
    candidates = audit_module.host_internal_coupling_candidates()
    assert "app/host/adapters/learning/review_tasks.py" in {
        item["path"] for item in candidates
    }


def test_autonomous_engineering_host_router_is_a_thin_module_bootstrap():
    import ast

    root = audit_module.ROOT
    wrapper_path = root / "app/host/adapters/autonomous_engineering/router.py"
    module_path = root / "app/modules/autonomous_engineering/api/host_adapter.py"
    wrapper = wrapper_path.read_text(encoding="utf-8")
    module = module_path.read_text(encoding="utf-8")
    tree = ast.parse(wrapper, filename=str(wrapper_path))
    assert not any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        for node in tree.body
    )
    assert "_implementation.configure_router()" in wrapper
    assert "app.modules.autonomous_engineering.api" in wrapper
    assert "from .security import require_loopback_client" in module
    assert "loopback_dependency=require_loopback_client" in module
    assert "app.host" not in module
    assert "app.task_routes" not in module


def test_host_schema_registry_only_composes_module_owned_legacy_migrations():
    import ast

    source = (audit_module.ROOT / "app/host/schema_registry.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    sql_literals = [
        node.value for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    ]
    module_schema_statements = [
        statement for statement in sql_literals
        if statement.lstrip().upper().startswith(("CREATE TABLE", "ALTER TABLE", "DROP TABLE", "CREATE INDEX"))
        and "CREATE TABLE settings" not in statement
    ]
    assert not module_schema_statements
    assert "_HOST_LEARNING_MIGRATIONS" not in source
    assert "LEARNING_OWNED_LEGACY_MIGRATIONS" in source
