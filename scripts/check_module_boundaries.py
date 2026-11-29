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



def scan_standalone_module_boundaries(repository_root: Path) -> tuple[int, list[str]]:
    """Validate the portable package layout and prohibit host/sibling imports."""
    modules_root = repository_root / "modules"
    if not modules_root.is_dir():
        return 0, []
    module_dirs = sorted(p for p in modules_root.iterdir() if p.is_dir() and not p.name.startswith("_"))
    violations: list[str] = []
    package_owners: dict[str, str] = {}
    module_packages: dict[str, list[Path]] = {}

    for module_dir in module_dirs:
        for required in ("pyproject.toml", "README.md", "LICENSE", "src", "tests"):
            if not (module_dir / required).exists():
                violations.append(f"{module_dir.relative_to(repository_root)}: missing required {required}")
        src_root = module_dir / "src"
        packages = sorted(p for p in src_root.iterdir() if p.is_dir() and (p / "__init__.py").is_file()) if src_root.is_dir() else []
        if not packages:
            violations.append(f"{module_dir.relative_to(repository_root)}: src/ must contain an importable Python package")
        module_packages[module_dir.name] = packages
        for package in packages:
            name = package.name
            previous = package_owners.get(name)
            if previous and previous != module_dir.name:
                violations.append(f"{module_dir.relative_to(repository_root)}: package name '{name}' is already owned by module '{previous}'")
            package_owners[name] = module_dir.name

    for module_dir in module_dirs:
        for package in module_packages[module_dir.name]:
            package_name = package.name
            for source in sorted(package.rglob("*.py")):
                try:
                    tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
                except (OSError, UnicodeError, SyntaxError) as exc:
                    violations.append(f"{source.relative_to(repository_root)}: cannot parse: {exc}")
                    continue
                rel = source.relative_to(package)
                package_parts = [package_name, *rel.parent.parts]
                if source.name == "__init__.py":
                    current_package = package_parts
                else:
                    current_package = package_parts
                for node in ast.walk(tree):
                    if not isinstance(node, (ast.Import, ast.ImportFrom)):
                        continue
                    targets: set[str] = set()
                    if isinstance(node, ast.Import):
                        targets.update(alias.name for alias in node.names)
                    elif node.level == 0:
                        if node.module:
                            targets.add(node.module)
                        if node.module in (None, ""):
                            targets.update(alias.name for alias in node.names if alias.name != "*")
                    else:
                        remove = node.level - 1
                        if remove >= len(current_package):
                            violations.append(f"{source.relative_to(repository_root)}:{node.lineno}: relative import escapes its package")
                            continue
                        base_parts = current_package[: len(current_package) - remove]
                        if node.module:
                            base_parts.extend(node.module.split("."))
                        targets.add(".".join(base_parts))
                    for target in targets:
                        root_name = target.split(".", 1)[0]
                        if root_name in {"app", "modules"}:
                            violations.append(f"{source.relative_to(repository_root)}:{node.lineno}: standalone module imports host/repository namespace '{target}'")
                        owner = package_owners.get(root_name)
                        if owner and owner != module_dir.name:
                            violations.append(f"{source.relative_to(repository_root)}:{node.lineno}: module '{module_dir.name}' imports package '{root_name}' owned by module '{owner}'")
    # Package tests must be portable too: they may import their own public
    # package and test dependencies, but never the host application or a sibling.
    for module_dir in module_dirs:
        tests_root = module_dir / "tests"
        if not tests_root.is_dir():
            continue
        for source in sorted(tests_root.rglob("*.py")):
            try:
                tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
            except (OSError, UnicodeError, SyntaxError) as exc:
                violations.append(f"{source.relative_to(repository_root)}: cannot parse: {exc}")
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    targets = {alias.name for alias in node.names}
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    targets = {node.module or ""}
                    if not node.module:
                        targets.update(alias.name for alias in node.names if alias.name != "*")
                else:
                    continue
                for target in targets:
                    root_name = target.split(".", 1)[0]
                    if root_name in {"app", "modules"}:
                        violations.append(
                            f"{source.relative_to(repository_root)}:{node.lineno}: "
                            f"standalone module test imports host/repository namespace '{target}'"
                        )
                    owner = package_owners.get(root_name)
                    if owner and owner != module_dir.name:
                        violations.append(
                            f"{source.relative_to(repository_root)}:{node.lineno}: "
                            f"test in module '{module_dir.name}' imports package '{root_name}' owned by module '{owner}'"
                        )
    return len(module_dirs), sorted(set(violations))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-root", type=Path, default=Path(__file__).resolve().parents[1] / "app")
    args = parser.parse_args()
    count, violations = scan_module_boundaries(args.app_root.resolve())
    repository_root = args.app_root.resolve().parent
    standalone_count, standalone_violations = scan_standalone_module_boundaries(repository_root)
    violations.extend(standalone_violations)
    print(f"Scanned {count} migrated application module(s) and {standalone_count} standalone package module(s).")
    if count == 0:
        print("No app/modules packages exist yet; legacy flat modules are not covered by this gate.")
    if violations:
        print("Module boundary violations:")
        for item in violations:
            print(f"  - {item}")
        return 1
    print("No cross-module implementation imports or standalone package boundary violations detected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
