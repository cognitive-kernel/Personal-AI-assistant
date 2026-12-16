"""Change-based module test-scope expansion from declared module contracts."""

from __future__ import annotations

import tomllib
from pathlib import Path
from collections.abc import Iterable, Sequence


def expand_module_test_scope(
    modules_root: Path,
    module_names: Sequence[str],
    selected_modules: Iterable[str],
) -> list[str]:
    """Include one-hop module dependencies and direct consumers.

    Both directions are intentional: a changed module must be tested with its
    direct prerequisites, and its direct API consumers must run contract tests.
    The expansion is one hop only; it never silently escalates a module change
    into a full-project test run.
    """
    known = set(module_names)
    selected = set(selected_modules)
    if not selected:
        return []
    unknown_selected = selected - known
    if unknown_selected:
        raise ValueError(f"Unknown selected modules: {sorted(unknown_selected)}")

    dependencies: dict[str, set[str]] = {}
    for module_name in module_names:
        manifest_path = modules_root / module_name / "module.toml"
        try:
            manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as exc:
            # A missing or malformed manifest must never cause CI to narrow
            # its test matrix based on incomplete dependency information.
            raise ValueError(f"Cannot determine dependencies for {module_name}: {exc}") from exc

        module_dependencies: set[str] = set()
        declared = manifest.get("dependencies", {})
        if isinstance(declared, dict):
            for dependency_name, declaration in declared.items():
                normalized = str(dependency_name).replace("-", "_")
                if normalized in known and isinstance(declaration, dict):
                    module_dependencies.add(normalized)

        optional = manifest.get("optional_dependencies", {})
        if isinstance(optional, dict):
            for declaration in optional.values():
                if not isinstance(declaration, dict):
                    continue
                target = declaration.get("target_module")
                if isinstance(target, str):
                    normalized = target.replace("-", "_")
                    if normalized in known:
                        module_dependencies.add(normalized)

        dependencies[module_name] = module_dependencies

    expanded = set(selected)
    for module_name in selected:
        expanded.update(dependencies[module_name])
        expanded.update(
            consumer
            for consumer, required in dependencies.items()
            if module_name in required
        )
    return sorted(expanded)
