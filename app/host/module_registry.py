"""Host-side module discovery and declarative task-handler configuration."""
from __future__ import annotations

import os
import tomllib
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from typing import Any


class ModuleRegistryError(RuntimeError):
    """Raised when module manifests contain invalid or conflicting task routes."""


def _validate_base_url(value: str) -> str:
    parsed = urlsplit(value)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        raise ModuleRegistryError("Module API base URL must be an absolute HTTP(S) origin.")
    if parsed.scheme == "http":
        import ipaddress

        try:
            loopback = ipaddress.ip_address(parsed.hostname).is_loopback
        except ValueError:
            loopback = parsed.hostname.casefold() == "localhost"
        if not loopback:
            raise ModuleRegistryError("Non-loopback module API base URLs must use HTTPS.")
    return f"{parsed.scheme}://{parsed.netloc}"


def discover_task_handlers(
    *,
    module_names: set[str] | frozenset[str] | None = None,
    modules_root: str | Path | None = None,
    base_url: str | None = None,
) -> dict[str, dict[str, Any]]:
    """Build plain Task Runtime endpoint configuration from module.toml without importing modules."""
    root = Path(modules_root) if modules_root is not None else Path(__file__).resolve().parents[1] / "modules"
    if not root.is_dir():
        raise ModuleRegistryError("Module directory does not exist.")
    configured_base = (
        base_url
        or os.environ.get("TASK_RUNTIME_MODULES_BASE_URL", "").strip()
        or "http://127.0.0.1:8000"
    )
    origin = _validate_base_url(configured_base)
    os.environ.setdefault(
        "TASK_RUNTIME_API_BASE_URL",
        os.environ.get("TASK_RUNTIME_MODULES_BASE_URL", origin).strip() or origin,
    )

    manifests: list[tuple[str, dict[str, Any]]] = []
    for manifest_path in sorted(root.glob("*/module.toml")):
        module_name = manifest_path.parent.name
        try:
            manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as exc:
            raise ModuleRegistryError(f"Could not read module manifest: {module_name}") from exc
        manifests.append((module_name, manifest))

    # Only populate optional dependency origins for normal Host discovery.
    # An explicit base_url is a scoped override for task handlers; setting every
    # optional client URL here leaks unrelated configuration into the process.
    if base_url is None:
        installed_modules = {name for name, _manifest in manifests}
        for _module_name, manifest in manifests:
            optional_dependencies = manifest.get("optional_dependencies")
            if not isinstance(optional_dependencies, dict):
                continue
            for dependency_name, dependency in optional_dependencies.items():
                if not isinstance(dependency, dict):
                    continue
                target_module = dependency.get("target_module", dependency_name)
                base_url_env = dependency.get("base_url_env")
                if (
                    target_module in installed_modules
                    and isinstance(base_url_env, str)
                    and base_url_env.strip()
                ):
                    os.environ.setdefault(base_url_env, origin)

    endpoints: dict[str, dict[str, Any]] = {}
    for module_name, manifest in manifests:
        if module_names is not None and module_name not in module_names:
            continue
        config = manifest.get("task_handlers")
        if not isinstance(config, dict):
            continue
        enabled_env = config.get("enabled_env")
        if isinstance(enabled_env, str) and enabled_env.strip():
            state = os.environ.get(enabled_env, "").strip().casefold()
            if state in {"0", "false", "no", "off", "disabled"}:
                continue
        if config.get("enabled_by_default", True) is False:
            continue
        endpoint = config.get("endpoint")
        task_types = config.get("task_types")
        token_env = config.get("token_env")
        timeout_ms = config.get("timeout_ms", 30000)
        if (
            config.get("contract") != "module-task-execution"
            or config.get("contract_version") != 1
            or not isinstance(endpoint, str)
            or not endpoint.startswith("/")
            or "?" in endpoint
            or "#" in endpoint
            or not isinstance(task_types, list)
            or not task_types
            or any(not isinstance(item, str) or not item.strip() for item in task_types)
            or isinstance(timeout_ms, bool)
            or not isinstance(timeout_ms, int)
            or not 100 <= timeout_ms <= 300000
        ):
            raise ModuleRegistryError(f"Invalid task handler contract in module: {module_name}")
        module_base_env = config.get("base_url_env")
        if isinstance(module_base_env, str) and module_base_env.strip():
            if base_url is not None:
                # An explicit caller-supplied origin is authoritative (notably for
                # embedded/test deployments); do not silently route one module to
                # a stale environment URL while sibling modules use this origin.
                os.environ[module_base_env] = origin
            else:
                os.environ.setdefault(module_base_env, origin)
        module_base = (
            origin
            if base_url is not None
            else (
                os.environ.get(module_base_env, "").strip()
                if isinstance(module_base_env, str) and module_base_env.strip()
                else ""
            )
        )
        resolved_base = _validate_base_url(module_base) if module_base else origin
        url = urljoin(resolved_base.rstrip("/") + "/", endpoint.lstrip("/"))
        for task_type in task_types:
            normalized = task_type.strip()
            if normalized in endpoints:
                raise ModuleRegistryError(f"Task type is registered by more than one module: {normalized}")
            endpoints[normalized] = {
                "url": url,
                "token_env": token_env if isinstance(token_env, str) else None,
                "timeout_seconds": timeout_ms / 1000,
            }
    return endpoints
