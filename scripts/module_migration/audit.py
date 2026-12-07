#!/usr/bin/env python3
"""Read-only migration audit: discover Python imports and path-sensitive code.

This tool does not move or modify application files. It emits JSON so module
ownership and dependency edges can be reviewed before any filesystem change.
"""
from __future__ import annotations

import argparse
import ast
import json
import posixpath
import re
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCAN_ROOTS = ("app", "tests", "scripts")
OWNERSHIP_MANIFEST = ROOT / "scripts" / "module_migration" / "file_ownership.json"


def _explicit_owners() -> dict[str, str]:
    if not OWNERSHIP_MANIFEST.is_file():
        return {}
    try:
        payload = json.loads(OWNERSHIP_MANIFEST.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    if not isinstance(payload, dict):
        return {}
    owners = payload.get("owners", {})
    return owners if isinstance(owners, dict) else {}


EXPLICIT_OWNERS = _explicit_owners()

# Reviewed unresolved dynamic import: Autonomous Engineering's lazy public
# exports select only relative submodules listed in its local _EXPORTS mapping.
DYNAMIC_IMPORT_ALLOWLIST = {
    "app/modules/autonomous_engineering/__init__.py":
        "Lazy public exports resolve relative to this same package via _EXPORTS.",
}


def validate_explicit_owners(
    root: Path = ROOT,
    owners: dict[str, str] | None = None,
) -> list[dict[str, str]]:
    """Validate every reviewed ownership entry against the current repository tree."""
    selected = EXPLICIT_OWNERS if owners is None else owners
    modules_root = root / "app" / "modules"
    known_owners = (
        {path.name for path in modules_root.iterdir() if path.is_dir()}
        if modules_root.is_dir() else set()
    ) | {"host"}
    errors: list[dict[str, str]] = []
    for owned_path, owner in sorted(selected.items()):
        if not isinstance(owned_path, str) or not owned_path or Path(owned_path).is_absolute():
            errors.append({"path": str(owned_path), "error": "ownership path must be a non-empty relative path"})
            continue
        normalized = Path(owned_path).as_posix()
        if normalized != owned_path or ".." in Path(owned_path).parts:
            errors.append({"path": owned_path, "error": "ownership path must be normalized and remain inside repository"})
            continue
        if not isinstance(owner, str) or owner not in known_owners:
            errors.append({"path": owned_path, "error": f"unknown owner: {owner}"})
            continue
        if not (root / owned_path).is_file():
            errors.append({"path": owned_path, "error": "owned path does not exist"})
    return errors
PREFIX_OWNERS = {
    "ai_learning": "ai_learning",
    "autonomous_engineering": "autonomous_engineering",
    "ai_learning": "ai_learning",
    "learning": "learning",
    "curricula": "learning",
    "curriculum_evolution": "learning",
    "spaced_repetition": "learning",
    "browser_learning": "learning",
    "knowledge_base": "knowledge",
    "knowledge_lifecycle": "knowledge",
    "factual_": "knowledge",
    "claim_": "knowledge",
    "retrieval_evaluation": "knowledge",
    "experience": "experience",
    "research_": "research",
    "chat_research": "research",
    "web_sources": "research",
    "chat_audit": "chat",
    "chat_feedback": "chat",
    "chat_history": "chat",
    "programming_": "programming",
    "sandbox": "sandbox",
    "cloud_resource": "cloud_resources",
    "cloud_provider_adapters": "cloud_resources",
    "oci_quota": "cloud_quota",
    "kaggle_quota": "cloud_quota",
    "task_": "task_runtime",
    "db": "storage",
    "schema_": "storage",
    "storage_": "storage",
    "backup_scheduler": "storage",
    "ollama": "llm_runtime",
    "pinned_http": "llm_runtime",
    "self_improvement": "self_improvement",
    "answer_quality": "quality",
    "assessment_review": "quality",
    "config": "platform_adapters",
    "hardware": "platform_adapters",
    "windows_powershell": "platform_adapters",
    "usage_metrics": "llm_runtime",
    "autonomous_runner": "autonomous_engineering",
    "autonomous_state_broker": "autonomous_engineering",
    "autonomous_pending_task": "autonomous_engineering",
    "autonomousollama": "autonomous_engineering",
    "autonomouswindows": "autonomous_engineering",
    "autonomousstatebroker": "autonomous_engineering",
    "check_autonomous": "autonomous_engineering",
    "configure_autonomous_engineering": "autonomous_engineering",
    "ensure_autonomous": "autonomous_engineering",
    "provision_autonomous": "autonomous_engineering",
    "test_autonomous": "autonomous_engineering",
    "benchmark_ollama": "llm_runtime",
    "benchmark_task": "task_runtime",
    "evaluate_experience": "experience",
    "evaluate_factual": "knowledge",
    "evaluate_learning": "learning",
    "generate_learning": "learning",
    "inspect_sqlite": "storage",
    "repair_legacy_rejected": "knowledge",
    "run_answer_quality": "quality",
    "run_knowledge": "knowledge",
    "verify_ollama_context": "llm_runtime",
    "verify_ollama_tools": "autonomous_engineering",
}

def _is_host_compatibility_facade(path: Path) -> bool:
    """Keep thin root-level re-export shims Host-owned, not their moved implementation."""
    try:
        source = (ROOT / path).read_text(encoding="utf-8")
        tree = ast.parse(source)
    except (OSError, SyntaxError, UnicodeDecodeError):
        return False
    has_implementation = any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        for node in tree.body
    )
    if has_implementation:
        return False
    if "sys.modules[__name__]" in source:
        return True
    imports_module = any(
        isinstance(node, ast.ImportFrom)
        and node.module
        and ("modules." in node.module or "host.adapters" in node.module)
        for node in tree.body
    ) or any(
        isinstance(node, ast.Import)
        and any(
            "app.modules." in alias.name or "app.host.adapters." in alias.name
            for alias in node.names
        )
        for node in tree.body
    )
    return imports_module


def _prefix_owner_for_path(path: Path) -> str | None:
    parts = path.parts
    stem = path.stem
    if parts and parts[0] == "tests" and stem.startswith("test_"):
        stem = stem[5:]
    if (len(parts) >= 2 and parts[0] == "app") or (parts and parts[0] in {"tests", "scripts"}):
        for prefix, owner in PREFIX_OWNERS.items():
            if stem.casefold().startswith(prefix.casefold()):
                return owner
    return None


# These root-level modules are Host infrastructure, even though their names
# overlap legacy module prefixes such as "db" and "config". Keep this explicit
# allowlist stable across PR merge bases so ownership tests cannot regress.
HOST_INFRASTRUCTURE_PATHS = frozenset({
    "app/db.py",
    "app/config.py",
    "app/hardware.py",
    "app/windows_powershell.py",
})

# Track completed moves as well as their former Host locations. A migration is
# considered complete only when the legacy implementation is absent AND the
# module-owned destination exists. This prevents stale paths from silently
# disappearing from the audit while their replacement is accidentally deleted.
HOST_DOMAIN_LOGIC_MIGRATIONS = {
    "app/host/adapters/learning/candidate_experiences.py": (
        "learning",
        "app/modules/learning/application/candidate_failures.py",
        "candidate test/channel failure relationship logic",
    ),
    "app/host/adapters/learning/review_adapters.py": (
        "learning",
        "app/modules/learning/infrastructure/review_adapters.py",
        "review provider policy and execution",
    ),
}


# Reviewed Host adapters that only assemble module-owned implementations with Host infrastructure ports.
# They may supply authentication, transport and legacy database connections, but may not contain domain or API policy.
HOST_COMPOSITION_ADAPTERS = frozenset({
    "app/host/adapters/autonomous_engineering/router.py",
    "app/host/adapters/learning/candidate_routes.py",
    "app/host/adapters/learning/review_routes.py",
    "app/host/adapters/learning/learning_tasks.py",
    "app/host/adapters/learning/review_tasks.py",
    "app/host/adapters/research/chat.py",
    "app/host/adapters/knowledge/lifecycle.py",
})

def host_domain_logic_candidates(root: Path = ROOT) -> list[dict[str, str]]:
    """Return incomplete Host-to-module domain moves, including missing destinations."""
    candidates: list[dict[str, str]] = []
    for legacy_path, (module, destination, reason) in sorted(HOST_DOMAIN_LOGIC_MIGRATIONS.items()):
        legacy_exists = (root / legacy_path).is_file()
        destination_exists = (root / destination).is_file()
        if legacy_exists or not destination_exists:
            candidates.append({
                "path": legacy_path,
                "module": module,
                "reason": reason,
                "migrated_to": destination,
                "legacy_exists": str(legacy_exists).lower(),
                "destination_exists": str(destination_exists).lower(),
            })
    return candidates


# Manual review candidates discovered by inspecting actual runtime wiring and the
# legacy SQLite migration registry. These are tracked separately from AST import
# violations because Host-to-module imports can be valid only at public boundaries.
HOST_INTERNAL_COUPLING_CANDIDATES = {
    "app/host/schema_registry.py": (
        "multiple",
        "Host still defines module-owned schemas and orchestrates cross-module legacy data transfers; split migrations and importers into owning modules.",
    ),
    "app/host/adapters/learning/service.py": (
        "learning",
        "Injects Host database, LLM Runtime, Research, Knowledge, Experience and Platform objects through module ports.",
    ),
    "app/host/adapters/learning/capabilities.py": (
        "learning",
        "Configures Learning ports with Host database and in-process providers instead of module-owned adapters.",
    ),
    "app/host/adapters/learning/chat_candidates.py": (
        "learning",
        "Host adapter accesses Learning's retained-knowledge internals and legacy database instead of the module public API/private store.",
    ),
    "app/host/adapters/learning/candidate_routes.py": (
        "learning",
        "Imports Knowledge domain oracle implementations into Learning route composition.",
    ),
    "app/host/adapters/knowledge/lifecycle.py": (
        "learning",
        "Injects Host and sibling-module objects into Learning-owned candidate lifecycle logic.",
    ),
    "app/host/adapters/research/plan_tasks.py": (
        "research",
        "Calls Chat and LLM Runtime module services in-process from Research task composition.",
    ),
    "app/host/adapters/autonomous_engineering/model_pull.py": (
        "autonomous_engineering",
        "Overrides module service configuration with the Host Ollama adapter.",
    ),
    "app/host/adapters/autonomous_engineering/router.py": (
        "autonomous_engineering",
        "Host still owns the diagnostics, queue controls, process orchestration and runtime routes for Autonomous Engineering.",
    ),
    "app/host/adapters/learning/learning_tasks.py": (
        "learning",
        "Host task bridge still supplies the legacy Learning DB connection and in-process task/model objects.",
    ),
    "app/host/adapters/learning/review_routes.py": (
        "learning",
        "Host route composition still injects Sandbox, consent, channel ledger and enqueue objects into Learning.",
    ),
    "app/host/adapters/learning/review_tasks.py": (
        "learning",
        "Host task bridge still injects Sandbox, Experience and Learning provider objects into module-owned review orchestration.",
    ),
    "app/host/adapters/research/chat.py": (
        "research",
        "Compatibility bridge imports Research application internals rather than a public module entrypoint.",
    ),
    "app/host/adapters/research/chat_audit_http.py": (
        "research",
        "Host Chat-audit adapter imports Research infrastructure internals instead of using the Research public client contract.",
    ),
    "app/ai_learning/service.py": (
        "ai_learning",
        "Host compatibility adapter injects Host database settings and an in-process Host Ollama callable into AI Learning.",
    ),
    "app/ai_learning/db.py": (
        "ai_learning",
        "Host compatibility facade imports the AI Learning private database implementation directly.",
    ),
}

MODULE_HOST_PORT_CANDIDATES = {
    "app/modules/learning/application/ports.py": (
        "learning",
        "Learning exposes a Host-injected port registry rather than module-owned or external protocol adapters.",
    ),
    "app/modules/learning/application/learning_service.py": (
        "learning",
        "Core service obtains database, model, web, hardware and knowledge capabilities through Host ports.",
    ),
}


def host_internal_coupling_candidates(root: Path = ROOT) -> list[dict[str, str]]:
    """Return manually reviewed Host adapters that still contain module coupling."""
    return [
        {"path": path, "module": module, "reason": reason}
        for path, (module, reason) in sorted(HOST_INTERNAL_COUPLING_CANDIDATES.items())
        if (root / path).is_file()
    ]


def module_host_port_candidates(root: Path = ROOT) -> list[dict[str, str]]:
    """Detect runtime module code that still calls the Host port registry."""
    port_api_names = {"get_port", "port_proxy", "configure_ports", "configure_port"}
    candidates: list[dict[str, str]] = []
    modules_root = root / "app" / "modules"
    for module_dir in sorted(path for path in modules_root.iterdir() if path.is_dir()):
        for path in sorted(module_dir.rglob("*.py")):
            if "tests" in path.parts or path.name == "ports.py":
                continue
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            except (OSError, UnicodeDecodeError, SyntaxError):
                continue
            calls = set()
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                name = func.id if isinstance(func, ast.Name) else (
                    func.attr if isinstance(func, ast.Attribute) else ""
                )
                if name in port_api_names:
                    calls.add(name)
            if calls:
                candidates.append({
                    "path": path.relative_to(root).as_posix(),
                    "module": module_dir.name,
                    "reason": "Module runtime calls the Host port registry: " + ", ".join(sorted(calls)),
                })
    return candidates


def standalone_documentation_mismatches(root: Path = ROOT) -> list[dict[str, str]]:
    """Find README release-status claims that disagree with module.toml."""
    mismatches: list[dict[str, str]] = []
    for manifest in sorted((root / "app" / "modules").glob("*/module.toml")):
        try:
            payload = tomllib.loads(manifest.read_text(encoding="utf-8"))
            declared = bool(payload.get("module", {}).get("standalone", False))
            readme_path = manifest.parent / "README.md"
            readme = readme_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            continue
        match = re.search(
            r"Release status[^\n]*?\`standalone\s*=\s*(true|false)\`",
            readme,
            re.IGNORECASE,
        )
        if match is None:
            continue
        documented = match.group(1).casefold() == "true"
        if documented != declared:
            mismatches.append({
                "module": manifest.parent.name,
                "path": readme_path.relative_to(root).as_posix(),
                "manifest_standalone": str(declared).lower(),
                "readme_standalone": str(documented).lower(),
            })
    return mismatches


def host_internal_module_import_edges(edges: list[dict[str, object]]) -> list[dict[str, object]]:
    """Find Host runtime imports into non-public internals of module packages."""
    public_segments = {"api", "cli", "entrypoints", "bootstrap"}
    internal: list[dict[str, object]] = []
    for edge in edges:
        source = str(edge.get("source", ""))
        target = str(edge.get("resolved_target", ""))
        parts = target.split(".")
        if edge.get("source_owner") != "host" or not source.startswith("app/"):
            continue
        if source.startswith("app/modules/") or len(parts) < 4 or parts[:2] != ["app", "modules"]:
            continue
        if parts[3] in public_segments:
            continue
        internal.append({
            "source": source,
            "line": edge.get("line"),
            "target": target,
            "module": parts[2],
            "kind": edge.get("kind"),
        })
    return sorted(internal, key=lambda item: (str(item["source"]), int(item["line"] or 0), str(item["target"])))


def module_host_port_dependencies(root: Path = ROOT) -> list[dict[str, str]]:
    """Detect manifest-declared in-process Host ports, which are forbidden module dependencies."""
    candidates: list[dict[str, str]] = []
    for manifest in sorted((root / "app" / "modules").glob("*/module.toml")):
        try:
            payload = tomllib.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            continue
        sections = []
        for parent in ("optional_dependencies", "dependencies"):
            value = payload.get(parent, {})
            if isinstance(value, dict):
                sections.extend((name, config) for name, config in value.items() if isinstance(config, dict))
        for name, config in sections:
            if str(config.get("transport", config.get("protocol", ""))).strip().casefold() == "host-port":
                candidates.append({
                    "module": manifest.parent.name,
                    "dependency": str(name),
                    "path": manifest.relative_to(root).as_posix(),
                    "reason": "transport=host-port is an in-process Host dependency; use HTTP, subprocess or versioned file exchange.",
                })
    return candidates


# These files are Host composition adapters despite their domain-oriented names.
# They inject Host-owned runtime providers into portable module implementations.
HOST_ADAPTER_PATHS = frozenset({
    "app/assessment_review.py",
    "app/task_manager.py",
})


def owner_for_path(path: Path) -> str:
    normalized = path.as_posix()
    parts = path.parts
    if len(parts) >= 3 and parts[0] == "app" and parts[1] == "host":
        return "host"
    if len(parts) >= 3 and parts[0] == "app" and parts[1] == "modules":
        # app/modules/__init__.py is the namespace package initializer, not
        # a module package named "__init__.py".
        return "host" if parts[2] == "__init__.py" else parts[2]
    if normalized in HOST_ADAPTER_PATHS:
        return "host"
    # Root tests/scripts may be module-owned; respect the explicit manifest first,
    # then infer a module from the filename. Unclassified repository tooling remains Host-owned.
    explicit = EXPLICIT_OWNERS.get(normalized)
    if parts and parts[0] in {"tests", "scripts"}:
        if isinstance(explicit, str) and explicit.strip():
            return explicit
        return _prefix_owner_for_path(path) or "host"
    inferred = _prefix_owner_for_path(path)
    if (
        explicit == "host"
        and inferred
        and parts[0] == "app"
        and normalized not in HOST_INFRASTRUCTURE_PATHS
        and not _is_host_compatibility_facade(path)
    ):
        return inferred
    if isinstance(explicit, str) and explicit.strip():
        return explicit
    if len(parts) >= 2 and parts[0] == "app" and parts[1] == "ai_learning":
        return "ai_learning"
    return inferred or "unassigned"


def owner_for_import(name: str) -> str:
    """Resolve imports to the semantic owner of root compatibility or legacy modules."""
    parts = name.split(".")
    if len(parts) >= 3 and parts[0] == "app" and parts[1] == "host":
        return "host"
    if len(parts) >= 3 and parts[0] == "app" and parts[1] == "modules":
        return parts[2]
    if len(parts) >= 2 and parts[0] == "app":
        module_path = Path(*parts)
        for candidate in (module_path.with_suffix(".py"), module_path / "__init__.py"):
            if (ROOT / candidate).is_file():
                return owner_for_path(candidate)
        if parts[1] == "ai_learning":
            return "ai_learning"
        for prefix, owner in PREFIX_OWNERS.items():
            if parts[1].startswith(prefix):
                return owner
    return "external_or_unclassified"

def is_module_boundary_violation(
    source_path: str, source_owner: str, resolved_target: str
) -> bool:
    """Reject every app-internal import from a module to Host, Platform or another module."""
    if not source_path.startswith("app/modules/"):
        return False
    own_prefix = f"app.modules.{source_owner}"
    return resolved_target.startswith("app.") and not (
        resolved_target == own_prefix or resolved_target.startswith(own_prefix + ".")
    )


def module_name(path: Path) -> str:
    rel = path.with_suffix("")
    return ".".join(rel.parts)

class ImportVisitor(ast.NodeVisitor):
    def __init__(self):
        self.imports = []
        self.dynamic = []

    def visit_Import(self, node):
        for alias in node.names:
            self.imports.append({"name": alias.name, "line": node.lineno, "kind": "import"})
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        base = "." * node.level + (node.module or "")
        if node.level == 0 and node.module == "app" and node.names:
            # "from app import db" resolves to app.db, not merely the
            # unclassified app package. Preserve each imported module edge.
            for alias in node.names:
                if alias.name != "*":
                    self.imports.append({
                        "name": f"app.{alias.name}",
                        "line": node.lineno,
                        "kind": "from-import",
                    })
        elif node.level > 0 and node.module is None:
            # "from . import db, experience" is a set of concrete relative
            # module imports, not an import of the package namespace alone.
            for alias in node.names:
                if alias.name == "*":
                    self.dynamic.append({"call": "wildcard_from_import", "line": node.lineno})
                    continue
                self.imports.append({
                    "name": "." * node.level + alias.name,
                    "line": node.lineno,
                    "kind": "relative-from-import",
                })
        else:
            self.imports.append({"name": base, "line": node.lineno, "kind": "from"})
        self.generic_visit(node)

    def visit_Call(self, node):
        name = ""
        if isinstance(node.func, ast.Name):
            name = node.func.id
        elif isinstance(node.func, ast.Attribute):
            name = node.func.attr
        if name in {"__import__", "import_module", "spec_from_file_location"}:
            item = {"call": name, "line": node.lineno}
            if node.args:
                item["target_expression"] = ast.unparse(node.args[0])
            if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                item["target"] = node.args[0].value
            if name == "spec_from_file_location" and len(node.args) > 1:
                item["file_path_expression"] = ast.unparse(node.args[1])
                if isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str):
                    item["file_path"] = node.args[1].value
            self.dynamic.append(item)
        self.generic_visit(node)

UI_REFERENCE_RE = re.compile(
    r"""(?:\bfrom\s+|\bimport\s*\(?\s*|\b(?:src|href)\s*=\s*|\burl\(\s*)['"]([^'"]+)['"]""",
    re.IGNORECASE,
)
UI_ROUTE_REFERENCE_RE = re.compile(r"""['"](/(?:api|static|modules)/[^'"]+)['"]""", re.IGNORECASE)
UI_API_PREFIXES = {
    "ai_learning": ("/api/ai-learning",),
    "autonomous_engineering": ("/api/autonomous-engineering",),
    "chat": ("/api/chat",),
    "cloud_quota": ("/api/cloud-quota", "/api/kaggle", "/api/oci"),
    "cloud_resources": ("/api/cloud-resources",),
    "experience": ("/api/experiences",),
    "knowledge": ("/api/knowledge", "/api/factual"),
    "learning": ("/api/learning",),
    "llm_runtime": ("/api/ollama", "/api/llm-runtime"),
    "platform_adapters": ("/api/platform",),
    "programming": ("/api/programming",),
    "quality": ("/api/quality",),
    "research": ("/api/research",),
    "sandbox": ("/api/sandbox",),
    "self_improvement": ("/api/self-improvement",),
    "storage": ("/api/storage",),
    "task_runtime": ("/api/tasks",),
}


def module_ui_boundary_report(root: Path = ROOT) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Inventory module-owned UI and reject references into another package."""
    modules_root = root / "app" / "modules"
    modules = sorted(path.name for path in modules_root.iterdir() if path.is_dir())
    files: list[dict[str, str]] = []
    violations: list[dict[str, str]] = []
    suffixes = {".html", ".js", ".mjs", ".css", ".svg"}
    for module in modules:
        module_root = f"app/modules/{module}"
        for path in sorted((modules_root / module).rglob("*")):
            if not path.is_file() or path.suffix.lower() not in suffixes:
                continue
            relative = path.relative_to(root).as_posix()
            if not any(part in {"assets", "templates", "ui"} for part in path.relative_to(modules_root / module).parts[:-1]):
                continue
            files.append({"path": relative, "owner": module})
            source = path.read_text(encoding="utf-8", errors="replace")
            references = set(UI_REFERENCE_RE.findall(source)) | set(UI_ROUTE_REFERENCE_RE.findall(source))
            for reference in sorted(references):
                value = reference.strip()
                if not value or value.startswith(("http://", "https://", "//", "data:", "blob:", "#")):
                    continue
                target_module = None
                for other in modules:
                    if other == module:
                        continue
                    slug = other.replace("_", "-")
                    forbidden_prefixes = (
                        f"/static/{other}",
                        f"/static/{slug}",
                        f"/modules/{other}/",
                        f"/modules/{slug}/",
                        f"app/modules/{other}/",
                    )
                    if any(value == prefix or value.startswith(prefix + "/") for prefix in forbidden_prefixes):
                        target_module = other
                        break
                    if any(
                        value == prefix or value.startswith(prefix + "/")
                        for prefix in UI_API_PREFIXES.get(other, ())
                    ):
                        target_module = other
                        break
                if target_module is not None:
                    violations.append({
                        "source": relative,
                        "source_module": module,
                        "target_module": target_module,
                        "reference": value,
                    })
                    continue
                if value.startswith(("./", "../")):
                    clean_reference = value.split("?", 1)[0].split("#", 1)[0]
                    resolved = posixpath.normpath(
                        posixpath.join(posixpath.dirname(relative), clean_reference)
                    )
                    if not resolved.startswith(module_root + "/"):
                        sibling = next(
                            (
                                other for other in modules
                                if other != module
                                and resolved.startswith(f"app/modules/{other}/")
                            ),
                            "outside-module",
                        )
                        violations.append({
                            "source": relative,
                            "source_module": module,
                            "target_module": sibling,
                            "reference": value,
                        })
    return files, violations


def database_contract_report() -> list[dict[str, object]]:
    """Check that every module owns a DB adapter, unique path setting and DB tests."""
    modules_root = ROOT / "app" / "modules"
    report: list[dict[str, object]] = []
    for module_dir in sorted(path for path in modules_root.iterdir() if path.is_dir()):
        manifest_path = module_dir / "module.toml"
        errors: list[str] = []
        manifest: dict[str, object] = {}
        if not manifest_path.is_file():
            errors.append("missing module.toml")
        else:
            try:
                manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
            except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
                errors.append(f"invalid module.toml: {type(exc).__name__}")
        module = manifest.get("module", {})
        if not isinstance(module, dict):
            module = {}
            errors.append("missing [module] table")
        if not isinstance(module.get("standalone"), bool):
            errors.append("module.standalone must be an explicit boolean; false is valid until independence is proven")
        for required_field in ("name", "version", "entrypoint"):
            value = module.get(required_field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"missing module.{required_field}")
        if not (module_dir / "README.md").is_file():
            errors.append("missing module-owned README.md")
        if not (module_dir / "requirements.txt").is_file():
            errors.append("missing module-owned requirements.txt")
        if not (module_dir / "pyproject.toml").is_file():
            errors.append("missing module-owned installable pyproject.toml")
        packaging_test = module_dir / "tests" / "test_packaging.py"
        if not packaging_test.is_file():
            errors.append("missing isolated package-install acceptance test")

        database = manifest.get("database", {})
        if not isinstance(database, dict):
            database = {}
            errors.append("missing [database] table")
        env_names = [
            value for value in (
                database.get("environment"),
                database.get("settings_path_env"),
                database.get("audit_path_env"),
            )
            if isinstance(value, str) and value.strip()
        ]
        if not env_names:
            errors.append("missing module-specific database environment variable")
        adapter_candidates = (
            module_dir / "database.py",
            module_dir / "storage.py",
            module_dir / "infrastructure" / "database.py",
            module_dir / "infrastructure" / "database" / "store.py",
        )
        adapters = [path.relative_to(ROOT).as_posix() for path in adapter_candidates if path.is_file()]
        if not adapters:
            errors.append("missing module-owned database adapter")
        tests_root = module_dir / "tests"
        test_candidates = (
            list(module_dir.rglob("test_database.py"))
            + list(module_dir.rglob("test_store.py"))
            + list(module_dir.rglob("test_standalone.py"))
        )
        if not test_candidates:
            errors.append("missing module-owned database isolation tests")
        default_paths = [
            value for value in (database.get("default"), database.get("audit_default_path"))
            if isinstance(value, str) and value.strip()
        ]
        if not default_paths:
            errors.append("missing module-specific database default path")
        report.append({
            "module": module_dir.name,
            "standalone_claim": module.get("standalone"),
            "database_environments": env_names,
            "database_defaults": default_paths,
            "adapters": adapters,
            "test_files": [path.relative_to(ROOT).as_posix() for path in sorted(set(test_candidates))],
            "packaging_test": packaging_test.relative_to(ROOT).as_posix() if packaging_test.is_file() else None,
            "errors": errors,
            "passed": not errors,
        })
    return report


def parse_tracked_paths(git_ls_files_output: bytes) -> list[str]:
    """Decode the NUL-delimited output of ``git ls-files -z`` safely."""
    return [path.decode("utf-8") for path in git_ls_files_output.split(b"\0") if path]


def legacy_module_to_host_edges_fn(
    edges: list[dict[str, object]],
    root: Path = ROOT,
) -> list[dict[str, object]]:
    """Expose legacy module-owned files that still import Host implementation."""
    modules_root = root / "app" / "modules"
    if not modules_root.is_dir():
        return []
    module_names = {
        path.name for path in modules_root.iterdir() if path.is_dir()
    }
    return [
        edge for edge in edges
        if edge.get("source_owner") in module_names
        and edge.get("target_owner") == "host"
        and not str(edge.get("source", "")).startswith("app/modules/")
    ]


def standalone_claim_violations_fn(
    tracked_inventory: list[dict[str, str]],
    root: Path = ROOT,
) -> list[dict[str, object]]:
    """Reject standalone=true while module-owned tracked files remain outside the package."""
    modules_root = root / "app" / "modules"
    violations: list[dict[str, object]] = []
    if not modules_root.is_dir():
        return violations
    for module_dir in sorted(path for path in modules_root.iterdir() if path.is_dir()):
        manifest_path = module_dir / "module.toml"
        if not manifest_path.is_file():
            continue
        try:
            manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            continue
        module = manifest.get("module", {})
        if not isinstance(module, dict) or module.get("standalone") is not True:
            continue
        name = module_dir.name
        outside = [
            item["path"] for item in tracked_inventory
            if item.get("owner") == name
            and not item.get("path", "").startswith(f"app/modules/{name}/")
        ]
        if outside:
            violations.append({
                "module": name,
                "outside_file_count": len(outside),
                "examples": outside[:10],
                "error": "standalone=true is not allowed while module-owned tracked files remain outside its package",
            })
    return violations


def audit_gate_blockers(report: dict[str, object]) -> list[dict[str, object]]:
    """Return every non-zero condition that prevents module-isolation acceptance."""
    metrics = [
        ("tracked_unassigned", len(report.get("tracked_unassigned", []))),
        ("tracked_module_files_outside_owner", len(report.get("tracked_module_files_outside_owner", []))),
        ("unassigned_files", len(report.get("unassigned_files", []))),
        ("ownership_manifest_errors", len(report.get("ownership_manifest_errors", []))),
        ("parse_errors", len(report.get("parse_errors", []))),
        ("candidate_cross_module_edges", len(report.get("candidate_cross_module_edges", []))),
        ("legacy_module_to_host_edges", int(report.get("legacy_module_to_host_edge_count", 0))),
        ("host_internal_module_import_edges", int(report.get("host_internal_module_import_edge_count", 0))),
        ("host_internal_coupling_candidates", int(report.get("host_internal_coupling_candidate_count", 0))),
        ("module_host_port_candidates", int(report.get("module_host_port_candidate_count", 0))),
        ("module_host_port_dependencies", int(report.get("module_host_port_dependency_count", 0))),
        ("standalone_documentation_mismatches", int(report.get("standalone_documentation_mismatch_count", 0))),
        ("standalone_claim_violations", len(report.get("standalone_claim_violations", []))),
        ("database_contract_failures", len(report.get("database_contract_failures", []))),
        ("module_boundary_violations", int(report.get("module_boundary_violation_count", 0))),
        ("module_ui_boundary_violations", int(report.get("module_ui_boundary_violation_count", 0))),
        ("dynamic_import_boundary_violations", len(report.get("dynamic_import_boundary_violations", []))),
        ("dynamic_file_load_boundary_violations", len(report.get("dynamic_file_load_boundary_violations", []))),
        ("unapproved_unresolved_module_dynamic_imports", len(report.get("unapproved_unresolved_module_dynamic_imports", []))),
        ("module_owned_nonpackage_import_edges", int(report.get("module_owned_nonpackage_import_edge_count", 0))),
        ("module_test_to_host_edges", int(report.get("module_test_to_host_edge_count", 0))),
        ("module_script_to_host_edges", int(report.get("module_script_to_host_edge_count", 0))),
    ]
    return [{"metric": name, "count": count} for name, count in metrics if count]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="module-isolation-audit.json")
    args = parser.parse_args()
    files, edges, dynamic, parse_errors, path_sensitive = [], [], [], [], []
    dynamic_file_loads, dynamic_file_load_boundary_violations = [], []
    for root_name in SCAN_ROOTS:
        base = ROOT / root_name
        if not base.exists():
            continue
        for path in sorted(base.rglob("*.py")):
            if any(part in {".venv", "venv", "__pycache__"} for part in path.parts):
                continue
            rel = path.relative_to(ROOT)
            owner = owner_for_path(rel)
            files.append({"path": rel.as_posix(), "owner": owner})
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(rel))
            except (SyntaxError, UnicodeDecodeError) as exc:
                parse_errors.append({"path": rel.as_posix(), "error": str(exc)})
                continue
            visitor = ImportVisitor()
            visitor.visit(tree)
            source_module = module_name(rel)
            for item in visitor.imports:
                imported = item["name"]
                resolved = imported
                if imported.startswith("."):
                    package_parts = list(rel.with_suffix("").parts[:-1])
                    if rel.name == "__init__.py":
                        package_parts = list(rel.parent.parts)
                    level = len(imported) - len(imported.lstrip("."))
                    ascend = max(level - 1, 0)
                    package_parts = package_parts[: max(0, len(package_parts) - ascend)]
                    suffix = imported[level:]
                    resolved = ".".join(package_parts + ([suffix] if suffix else []))
                target_owner = owner_for_import(resolved)
                edges.append({
                    "source": rel.as_posix(), "source_owner": owner,
                    "target": imported, "resolved_target": resolved,
                    "target_owner": target_owner,
                    "line": item["line"], "kind": item["kind"],
                })
            if visitor.dynamic:
                dynamic.append({"path": rel.as_posix(), "calls": visitor.dynamic})
                for item in visitor.dynamic:
                    target = item.get("target")
                    if not isinstance(target, str):
                        continue
                    resolved = target
                    if target.startswith("."):
                        package_parts = list(rel.with_suffix("").parts[:-1])
                        if rel.name == "__init__.py":
                            package_parts = list(rel.parent.parts)
                        level = len(target) - len(target.lstrip("."))
                        ascend = max(level - 1, 0)
                        package_parts = package_parts[: max(0, len(package_parts) - ascend)]
                        suffix = target[level:]
                        resolved = ".".join(package_parts + ([suffix] if suffix else []))
                    edges.append({
                        "source": rel.as_posix(), "source_owner": owner,
                        "target": target, "resolved_target": resolved,
                        "target_owner": owner_for_import(resolved),
                        "line": item["line"], "kind": "dynamic-import",
                    })
                    file_path = item.get("file_path")
                    if isinstance(file_path, str):
                        resolved_path = (
                            posixpath.normpath(file_path.replace("\\\\", "/"))
                            if file_path.startswith("/")
                            else posixpath.normpath(posixpath.join(rel.parent.as_posix(), file_path.replace("\\\\", "/")))
                        )
                        load = {
                            "source": rel.as_posix(), "source_owner": owner,
                            "target_path": resolved_path, "line": item["line"],
                        }
                        dynamic_file_loads.append(load)
                        if rel.as_posix().startswith("app/modules/"):
                            own_root = f"app/modules/{owner}/"
                            if not resolved_path.startswith(own_root):
                                dynamic_file_load_boundary_violations.append(load)
            source = path.read_text(encoding="utf-8", errors="replace")
            markers = ("__file__", "Path.cwd(", "os.getcwd(", "StaticFiles(", "FileResponse(", "sqlite", "checkpoint", "lease", "lock")
            lines = source.splitlines()
            matches = {
                marker: [index + 1 for index, line in enumerate(lines) if marker in line]
                for marker in markers
            }
            found = [marker for marker, positions in matches.items() if positions]
            if found:
                path_sensitive.append({
                    "path": rel.as_posix(),
                    "markers": found,
                    "lines": {marker: matches[marker] for marker in found},
                })
    module_source_files = {
        item["path"]: item for item in files
        if item["path"].startswith("app/modules/")
    }
    module_boundary_violations = [
        edge for edge in edges
        if edge["source"] in module_source_files
        and is_module_boundary_violation(
            edge["source"], edge["source_owner"], edge["resolved_target"]
        )
    ]
    legacy_host_files = [
        item for item in files
        if item["path"].startswith("app/")
        and not item["path"].startswith("app/modules/")
        and item["owner"] not in {"unassigned", "host"}
    ]
    database_contracts = database_contract_report()
    module_ui_files, module_ui_boundary_violations = module_ui_boundary_report()
    environment_owners: dict[str, list[str]] = {}
    default_path_owners: dict[str, list[str]] = {}
    for item in database_contracts:
        for env_name in item.get("database_environments", []):
            environment_owners.setdefault(str(env_name), []).append(str(item["module"]))
        for default_path in item.get("database_defaults", []):
            default_path_owners.setdefault(str(default_path), []).append(str(item["module"]))
    for item in database_contracts:
        shared_envs = [
            name for name in item.get("database_environments", [])
            if len(environment_owners.get(str(name), [])) > 1
        ]
        shared_paths = [
            path for path in item.get("database_defaults", [])
            if len(default_path_owners.get(str(path), [])) > 1
        ]
        if shared_envs:
            item["errors"].append("database environment variable is shared by multiple modules: " + ", ".join(shared_envs))
            item["passed"] = False
        if shared_paths:
            item["errors"].append("database default path is shared by multiple modules: " + ", ".join(shared_paths))
            item["passed"] = False
    ownership_manifest_errors = validate_explicit_owners()
    if not OWNERSHIP_MANIFEST.is_file():
        ownership_manifest_errors.append({
            "path": OWNERSHIP_MANIFEST.relative_to(ROOT).as_posix(),
            "error": "ownership manifest is missing",
        })
    # Include every tracked file, not just Python source. Unknown ownership
    # remains explicit rather than silently assigning module assets to Host.
    tracked = subprocess.check_output(
        ["git", "ls-files", "-z"], cwd=ROOT
    )
    tracked_inventory = [
        {"path": name, "owner": owner_for_path(Path(name))}
        for name in sorted(set(parse_tracked_paths(tracked)))
    ]
    standalone_claim_violations = standalone_claim_violations_fn(
        tracked_inventory
    )
    candidate_cross_module_edges = [
        edge for edge in edges
        if edge["source_owner"] not in {"unassigned", "host"}
        and edge["target_owner"] not in {"external_or_unclassified", "unassigned", "host", edge["source_owner"]}
    ]
    legacy_module_to_host_edges = legacy_module_to_host_edges_fn(edges)
    legacy_module_to_host_edges_by_module: dict[str, int] = {}
    for edge in legacy_module_to_host_edges:
        owner = str(edge["source_owner"])
        legacy_module_to_host_edges_by_module[owner] = (
            legacy_module_to_host_edges_by_module.get(owner, 0) + 1
        )
    module_names = {
        path.name for path in (ROOT / "app" / "modules").iterdir() if path.is_dir()
    }
    module_owned_nonpackage_import_edges = [
        edge for edge in edges
        if edge["source_owner"] in module_names
        and not edge["source"].startswith("app/modules/")
    ]
    def _edge_counts_by_root(selected):
        counts: dict[str, int] = {}
        for edge in selected:
            root_name = str(edge["source"]).split("/", 1)[0]
            counts[root_name] = counts.get(root_name, 0) + 1
        return counts
    def _tracked_category(item):
        path = Path(item["path"])
        parts = path.parts
        if "tests" in parts or parts[0] == "tests":
            return "tests"
        if "assets" in parts:
            return "assets"
        if "migrations" in parts:
            return "migrations"
        if "scripts" in parts or parts[0] == "scripts":
            return "scripts"
        if "docs" in parts or path.suffix.lower() == ".md":
            return "docs"
        if path.name in {"module.toml", "pyproject.toml", "requirements.txt"} or path.suffix.lower() in {".toml", ".yml", ".yaml"}:
            return "configuration"
        if path.suffix.lower() in {".json", ".jsonl", ".txt"}:
            return "data_and_fixtures"
        return "source_or_other"
    tracked_category_counts: dict[str, int] = {}
    tracked_module_category_counts: dict[str, dict[str, int]] = {}
    for item in tracked_inventory:
        category = _tracked_category(item)
        tracked_category_counts[category] = tracked_category_counts.get(category, 0) + 1
        if item["owner"] in module_names:
            owner_counts = tracked_module_category_counts.setdefault(item["owner"], {})
            owner_counts[category] = owner_counts.get(category, 0) + 1
    unresolved_module_dynamic_imports = [
        {"path": item["path"], "call": call}
        for item in dynamic if item["path"].startswith("app/modules/")
        for call in item["calls"] if "target" not in call
    ]
    unapproved_unresolved_module_dynamic_imports = [
        item for item in unresolved_module_dynamic_imports
        if item["path"] not in DYNAMIC_IMPORT_ALLOWLIST
    ]
    module_test_to_host_edges = [
        edge for edge in module_owned_nonpackage_import_edges
        if edge["source"].startswith("tests/") and edge["target_owner"] == "host"
    ]
    module_script_to_host_edges = [
        edge for edge in module_owned_nonpackage_import_edges
        if edge["source"].startswith("scripts/") and edge["target_owner"] == "host"
    ]
    host_domain_candidates = host_domain_logic_candidates()
    report = {
        "schema_version": 9,
        "host_domain_logic_candidates": host_domain_candidates,
        "host_domain_logic_candidate_count": len(host_domain_candidates),
        "host_internal_coupling_candidates": host_internal_coupling_candidates(),
        "host_internal_coupling_candidate_count": len(host_internal_coupling_candidates()),
        "host_internal_module_import_edges": host_internal_module_import_edges(edges),
        "host_internal_module_import_edge_count": len(host_internal_module_import_edges(edges)),
        "module_host_port_candidates": module_host_port_candidates(),
        "module_host_port_candidate_count": len(module_host_port_candidates()),
        "module_host_port_dependencies": module_host_port_dependencies(),
        "module_host_port_dependency_count": len(module_host_port_dependencies()),
        "standalone_documentation_mismatches": standalone_documentation_mismatches(),
        "standalone_documentation_mismatch_count": len(standalone_documentation_mismatches()),
        "tracked_inventory": tracked_inventory,
        "tracked_unassigned": [
            item for item in tracked_inventory if item["owner"] == "unassigned"
        ],
        "tracked_module_files_outside_owner": [
            item for item in tracked_inventory
            if item["owner"] not in {"host", "unassigned"}
            and not item["path"].startswith(f"app/modules/{item['owner']}/")
        ],
        "standalone_claim_violations": standalone_claim_violations,
        "ownership_manifest": OWNERSHIP_MANIFEST.relative_to(ROOT).as_posix(),
        "explicit_ownership_entries": len(EXPLICIT_OWNERS),
        "ownership_manifest_errors": ownership_manifest_errors,
        "purpose": "read-only dependency inventory plus mandatory per-module database ownership checks",
        "database_contracts": database_contracts,
        "database_contract_failures": [item for item in database_contracts if not item["passed"]],
        "file_count": len(files),
        "files": files,
        "import_edges": edges,
        "dynamic_import_sites": dynamic,
        "dynamic_import_call_count": sum(len(item["calls"]) for item in dynamic),
        "unresolved_module_dynamic_imports": unresolved_module_dynamic_imports,
        "unapproved_unresolved_module_dynamic_imports": unapproved_unresolved_module_dynamic_imports,
        "dynamic_import_allowlist": DYNAMIC_IMPORT_ALLOWLIST,
        "dynamic_import_edges": [edge for edge in edges if edge["kind"] == "dynamic-import"],
        "dynamic_import_boundary_violations": [
            edge for edge in edges
            if edge["kind"] == "dynamic-import"
            and edge["source"].startswith("app/modules/")
            and is_module_boundary_violation(
                edge["source"], edge["source_owner"], edge["resolved_target"]
            )
        ],
        "dynamic_file_loads": dynamic_file_loads,
        "dynamic_file_load_sites": [
            {"path": item["path"], "call": call}
            for item in dynamic for call in item["calls"]
            if call["call"] == "spec_from_file_location"
        ],
        "dynamic_file_load_boundary_violations": dynamic_file_load_boundary_violations,
        "unresolved_dynamic_import_call_count": sum(
            1 for item in dynamic for call in item["calls"] if "target" not in call
        ),
        "module_owned_nonpackage_import_edge_count": len(module_owned_nonpackage_import_edges),
        "module_owned_nonpackage_import_edges_by_root": _edge_counts_by_root(module_owned_nonpackage_import_edges),
        "module_test_to_host_edge_count": len(module_test_to_host_edges),
        "module_script_to_host_edge_count": len(module_script_to_host_edges),
        "tracked_non_python_count": sum(1 for item in tracked_inventory if Path(item["path"]).suffix.lower() != ".py"),
        "tracked_category_counts": tracked_category_counts,
        "tracked_module_category_counts": tracked_module_category_counts,
        "standalone_enabled_modules": [
            item["module"] for item in database_contracts if item.get("standalone_claim") is True
        ],
        "path_sensitive_sites": path_sensitive,
        "path_sensitive_marker_occurrences": sum(
            len(positions) for item in path_sensitive
            for positions in item.get("lines", {}).values()
        ),
        "parse_errors": parse_errors,
        "unassigned_files": [item for item in files if item["owner"] == "unassigned"],
        "candidate_cross_module_edges": candidate_cross_module_edges,
        "legacy_module_to_host_edges": legacy_module_to_host_edges,
        "legacy_module_to_host_edge_count": len(legacy_module_to_host_edges),
        "legacy_module_to_host_edges_by_module": legacy_module_to_host_edges_by_module,
        "legacy_module_dependency_edge_count": (
            len(candidate_cross_module_edges) + len(legacy_module_to_host_edges)
        ),
        "host_composition_edges": [
            edge for edge in edges
            if edge["source_owner"] == "host"
            and edge["target_owner"] not in {"external_or_unclassified", "unassigned", "host"}
        ],
        "module_boundary_violations": module_boundary_violations,
        "module_boundary_violation_count": len(module_boundary_violations),
        "module_ui_files": module_ui_files,
        "module_ui_boundary_violations": module_ui_boundary_violations,
        "module_ui_boundary_violation_count": len(module_ui_boundary_violations),
        "legacy_host_files_by_module": legacy_host_files,
        "legacy_host_file_count": len(legacy_host_files),
    }
    report["audit_gate_blockers"] = audit_gate_blockers(report)
    report["audit_gate_passed"] = not report["audit_gate_blockers"]
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": output.relative_to(ROOT).as_posix(),
        "tracked_file_count": len(tracked_inventory),
        "tracked_unassigned_count": len(report["tracked_unassigned"]),
        "tracked_module_files_outside_owner_count": len(report["tracked_module_files_outside_owner"]),
        "file_count": report["file_count"],
        "import_edges": len(edges),
        "dynamic_import_files": len(dynamic),
        "path_sensitive_files": len(path_sensitive),
        "parse_errors": len(parse_errors),
        "unassigned_files": len(report["unassigned_files"]),
        "candidate_cross_module_edges": len(report["candidate_cross_module_edges"]),
        "legacy_module_to_host_edges": report["legacy_module_to_host_edge_count"],
        "legacy_module_to_host_edges_by_module": report["legacy_module_to_host_edges_by_module"],
        "legacy_module_dependency_edges": report["legacy_module_dependency_edge_count"],
        "host_composition_edges": len(report["host_composition_edges"]),
        "module_boundary_violations": report["module_boundary_violation_count"],
        "module_ui_files": len(module_ui_files),
        "module_ui_boundary_violations": report["module_ui_boundary_violation_count"],
        "module_boundary_violation_details": module_boundary_violations[:20],
        "parse_error_details": parse_errors[:20],
        "legacy_host_files": report["legacy_host_file_count"],
        "host_domain_logic_candidates": report["host_domain_logic_candidate_count"],
        "host_internal_coupling_candidates": report["host_internal_coupling_candidate_count"],
        "host_internal_module_import_edges": report["host_internal_module_import_edge_count"],
        "module_host_port_candidates": report["module_host_port_candidate_count"],
        "module_host_port_dependencies": report["module_host_port_dependency_count"],
        "standalone_documentation_mismatches": report["standalone_documentation_mismatch_count"],
        "database_contracts": len(database_contracts),
        "database_contract_failures": len(report["database_contract_failures"]),
        "audit_gate_passed": report["audit_gate_passed"],
        "audit_gate_blockers": report["audit_gate_blockers"],
    }, ensure_ascii=False, indent=2))
    if report["audit_gate_blockers"]:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
