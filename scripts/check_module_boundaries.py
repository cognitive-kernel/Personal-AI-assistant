#!/usr/bin/env python3
"""Enforce file and import ownership boundaries between migrated application modules.

Only packages below app/modules are considered migrated modules. Shared contracts
and infrastructure belong in app/contracts and app/core; module implementations
must never import another module's implementation.
"""
from __future__ import annotations

import argparse
import ast
from pathlib import Path
import sys


def _module_name(path: Path, app_root: Path) -> str:
    relative = path.relative_to(app_root)
    parts = list(relative.with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(("app", *parts))


def _resolve_import(node: ast.Import | ast.ImportFrom, current: str, is_package: bool) -> set[str]:
    if isinstance(node, ast.Import):
        return {alias.name for alias in node.names}
    if node.level == 0:
        base = node.module or ""
    else:
        parts = current.split(".")
        package = parts if is_package else parts[:-1]
        remove = node.level - 1
        if remove >= len(package):
            return set()
        base_parts = package[: len(package) - remove]
        if node.module:
            base_parts.extend(node.module.split("."))
        base = ".".join(base_parts)
    targets = {base} if base else set()
    if base == "app.modules":
        targets.update(f"{base}.{alias.name}" for alias in node.names if alias.name != "*")
    return targets


def scan_module_boundaries(app_root: Path) -> tuple[int, list[str]]:
    modules_root = app_root / "modules"
    if not modules_root.is_dir():
        return 0, []
    module_dirs = sorted(p for p in modules_root.iterdir() if p.is_dir() and not p.name.startswith("_"))
    module_names = {p.name for p in module_dirs}
    violations: list[str] = []

    for module_dir in module_dirs:
        if not (module_dir / "__init__.py").is_file():
            violations.append(f"{module_dir.relative_to(app_root.parent)}: missing __init__.py")
        for source in sorted(module_dir.rglob("*.py")):
            try:
                tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
            except (OSError, UnicodeError, SyntaxError) as exc:
                violations.append(f"{source.relative_to(app_root.parent)}: cannot parse: {exc}")
                continue
            current = _module_name(source, app_root)
            is_package = source.name == "__init__.py"
            for node in ast.walk(tree):
                if not isinstance(node, (ast.Import, ast.ImportFrom)):
                    continue
                for target in _resolve_import(node, current, is_package):
                    prefix = "app.modules."
                    if target.startswith(prefix):
                        remainder = target[len(prefix):]
                        imported_owner = remainder.split(".", 1)[0]
                        if imported_owner in module_names and imported_owner != module_dir.name:
                            violations.append(
                                f"{source.relative_to(app_root.parent)}:{node.lineno}: "
                                f"module '{module_dir.name}' imports implementation from '{imported_owner}'"
                            )

    # Core and public contracts are dependency roots, never consumers of modules.
    for shared_name in ("core", "contracts"):
        shared_root = app_root / shared_name
        if not shared_root.is_dir():
            continue
        for source in sorted(shared_root.rglob("*.py")):
            try:
                tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
            except (OSError, UnicodeError, SyntaxError) as exc:
                violations.append(f"{source.relative_to(app_root.parent)}: cannot parse: {exc}")
                continue
            for node in ast.walk(tree):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    for target in _resolve_import(node, _module_name(source, app_root), source.name == "__init__.py"):
                        if target.startswith("app.modules."):
                            owner = target[len("app.modules."):].split(".", 1)[0]
                            if owner in module_names:
                                violations.append(
                                    f"{source.relative_to(app_root.parent)}:{node.lineno}: "
                                    f"shared layer imports module implementation '{owner}'"
                                )
    return len(module_dirs), sorted(set(violations))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-root", type=Path, default=Path(__file__).resolve().parents[1] / "app")
    args = parser.parse_args()
    count, violations = scan_module_boundaries(args.app_root.resolve())
    print(f"Scanned {count} migrated application module(s).")
    if count == 0:
        print("No app/modules packages exist yet; legacy flat modules are not covered by this gate.")
    if violations:
        print("Module boundary violations:")
        for item in violations:
            print(f"  - {item}")
        return 1
    print("No cross-module implementation imports detected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
