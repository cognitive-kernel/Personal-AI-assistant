from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import main as main_module
from app.main import app


_HTTP_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}


def _schema_name(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, type):
        return f"{value.__module__}.{value.__qualname__}"
    return str(value)


def _success_responses(operation: dict[str, Any]) -> dict[str, Any]:
    return {
        code: response
        for code, response in operation.get("responses", {}).items()
        if str(code).startswith("2")
    }


def _join_route_path(prefix: str, path: str) -> str:
    if not prefix:
        return path
    if not path or path == "/":
        return prefix.rstrip("/") or "/"
    return f"{prefix.rstrip('/')}/{path.lstrip('/')}"


def _iter_api_routes(application, prefix: str = "", visited: set[int] | None = None):
    """Walk FastAPI's effective route tree without assuming routes are flat."""
    routes = getattr(application, "routes", ())
    try:
        from fastapi.routing import iter_route_contexts
    except ImportError:
        iter_route_contexts = None

    if iter_route_contexts is not None:
        for context in iter_route_contexts(routes):
            route = getattr(context, "route", None)
            path = getattr(context, "path", None)
            if isinstance(path, str):
                path = re.sub(r"\{([A-Za-z_][A-Za-z0-9_]*):[^}]+\}", r"{\1}", path)
            if route is None or not isinstance(path, str) or not path.startswith("/api/"):
                continue
            if getattr(route, "endpoint", None) is not None and getattr(route, "methods", None):
                yield route, path
        return

    # Compatibility path for FastAPI versions that still expose a flat route list.
    if visited is None:
        visited = set()
    marker = id(application)
    if marker in visited:
        return
    visited.add(marker)
    for route in routes:
        path = getattr(route, "path", None)
        if isinstance(path, str):
            full_path = _join_route_path(prefix, path)
            endpoint = getattr(route, "endpoint", None)
            methods = getattr(route, "methods", None)
            if endpoint is not None and methods:
                if full_path.startswith("/api/"):
                    yield route, full_path
                continue
        else:
            effective = getattr(route, "effective_route_contexts", None)
            if callable(effective):
                for context in effective():
                    nested_route = getattr(context, "route", None)
                    nested_path = getattr(context, "path", None)
                    if (
                        nested_route is not None
                        and isinstance(nested_path, str)
                        and nested_path.startswith("/api/")
                        and getattr(nested_route, "endpoint", None) is not None
                        and getattr(nested_route, "methods", None)
                    ):
                        yield nested_route, nested_path
                continue
            original_router = getattr(route, "original_router", None)
            include_context = getattr(route, "include_context", None)
            nested_prefix = getattr(include_context, "prefix", "")
            if original_router is not None:
                yield from _iter_api_routes(original_router, _join_route_path(prefix, nested_prefix), visited)
                continue
            child = getattr(route, "app", None)
            if child is not None and hasattr(child, "routes"):
                yield from _iter_api_routes(child, prefix, visited)


def _registered_router_sources(application):
    """Return router objects composed into app.main, including module-owned routers."""
    for name, value in sorted(vars(main_module).items()):
        if value is application:
            continue
        candidate = None
        if name.endswith("_router") and hasattr(value, "routes"):
            candidate = value
        elif name.endswith("_routes"):
            candidate = getattr(value, "router", None)
        if candidate is not None and hasattr(candidate, "routes"):
            yield name, candidate


def build_api_contract_inventory(application=app) -> dict[str, Any]:
    """Return a deterministic, read-only inventory of every registered /api route."""
    openapi = application.openapi()
    openapi_paths = openapi.get("paths", {})
    route_entries: list[dict[str, Any]] = []
    route_keys: Counter[tuple[str, str]] = Counter()
    operation_ids: defaultdict[str, list[str]] = defaultdict(list)

    route_type_counts = Counter(type(route).__name__ for route in application.routes)
    route_sources = [("app", application)]
    app_endpoint_keys: set[tuple[str, str, str, str]] = set()
    router_endpoint_keys: set[tuple[str, str, str, str]] = set()
    for source_name, source in route_sources:
        for route, route_path in _iter_api_routes(source):
            endpoint = route.endpoint
            endpoint_module = getattr(endpoint, "__module__", type(endpoint).__module__)
            endpoint_name = getattr(endpoint, "__qualname__", type(endpoint).__qualname__)
            methods = sorted({str(method).upper() for method in (getattr(route, "methods", None) or set())} & _HTTP_METHODS)
            for method in methods:
                endpoint_key = (method, route_path, endpoint_module, endpoint_name)
                if source_name != "app":
                    if endpoint_key in app_endpoint_keys or endpoint_key in router_endpoint_keys:
                        continue
                    router_endpoint_keys.add(endpoint_key)
                else:
                    app_endpoint_keys.add(endpoint_key)
                key = (method, route_path)
                route_keys[key] += 1
                operation = openapi_paths.get(route_path, {}).get(method.lower())
                if operation:
                    operation_id = operation.get("operationId")
                    if operation_id:
                        operation_ids[operation_id].append(f"{method} {route_path}")
                    parameters = [
                        {
                            "name": item.get("name"),
                            "in": item.get("in"),
                            "required": bool(item.get("required", False)),
                            "schema": item.get("schema", {}),
                        }
                        for item in operation.get("parameters", [])
                    ]
                    request_body = operation.get("requestBody") or {}
                    body_content = request_body.get("content") or {}
                    request_schemas = {
                        media_type: value.get("schema", {})
                        for media_type, value in sorted(body_content.items())
                    }
                    success_responses = _success_responses(operation)
                    response_schemas = {}
                    for code, response in sorted(success_responses.items()):
                        response_schemas[code] = {
                            media_type: value.get("schema", {})
                            for media_type, value in sorted((response.get("content") or {}).items())
                        }
                    summary = operation.get("summary")
                    tags = operation.get("tags", [])
                else:
                    operation_id = None
                    parameters = []
                    request_body = {}
                    request_schemas = {}
                    success_responses = {}
                    response_schemas = {}
                    summary = None
                    tags = []

                route_entries.append(
                    {
                        "method": method,
                        "path": route_path,
                        "endpoint": (
                            f"{getattr(endpoint, '__module__', type(endpoint).__module__)}."
                            f"{getattr(endpoint, '__qualname__', type(endpoint).__qualname__)}"
                        ),
                        "route_name": getattr(route, "name", getattr(endpoint, "__name__", None)),
                        "tags": tags,
                        "summary": summary,
                        "include_in_schema": bool(getattr(route, "include_in_schema", True)),
                        "operation_id": operation_id,
                        "status_code": getattr(route, "status_code", None),
                        "response_model": _schema_name(getattr(route, "response_model", None)),
                        "request_body_required": bool(request_body.get("required", False)),
                        "request_body_schemas": request_schemas,
                        "parameters": parameters,
                        "success_response_schemas": response_schemas,
                        "mutating": method not in {"GET", "HEAD", "OPTIONS"},
                    }
                )

    documented_operations = []
    for path, path_item in sorted(openapi_paths.items()):
        if not path.startswith("/api/"):
            continue
        for method, operation in sorted(path_item.items()):
            if method.upper() not in _HTTP_METHODS:
                continue
            documented_operations.append((method.upper(), path, operation.get("operationId")))

    inventory_keys = {(item["method"], item["path"]) for item in route_entries}
    documented_keys = {(method, path) for method, path, _operation_id in documented_operations}
    missing_from_inventory = sorted(
        f"{method} {path}" for method, path in documented_keys - inventory_keys
    )
    not_documented = sorted(
        f"{method} {path}"
        for method, path in inventory_keys - documented_keys
        if any(
            item["method"] == method and item["path"] == path and item["include_in_schema"]
            for item in route_entries
        )
    )
    duplicate_operation_ids = {
        operation_id: sorted(locations)
        for operation_id, locations in sorted(operation_ids.items())
        if len(locations) > 1
    }
    missing_operation_ids = sorted(
        f"{method} {path}"
        for method, path, operation_id in documented_operations
        if not operation_id
    )
    missing_success_responses = sorted(
        f"{method} {path}"
        for method, path, operation_id in documented_operations
        if not _success_responses(openapi_paths[path][method.lower()])
    )

    path_id_gaps = []
    limit_gaps = []
    mutations_without_body = []
    for item in route_entries:
        for parameter in item["parameters"]:
            schema = parameter["schema"]
            if parameter["in"] == "path" and schema.get("type") == "integer":
                if schema.get("minimum") is None or schema.get("minimum", 0) < 1:
                    path_id_gaps.append(f"{item['method']} {item['path']}:{parameter['name']}")
            if parameter["in"] == "query" and parameter["name"] == "limit":
                if "minimum" not in schema or "maximum" not in schema:
                    limit_gaps.append(f"{item['method']} {item['path']}:limit")
        if item["mutating"] and not item["request_body_schemas"]:
            mutations_without_body.append(f"{item['method']} {item['path']}")

    route_entries.sort(key=lambda item: (item["path"], item["method"], item["endpoint"]))
    return {
        "inventory_version": 1,
        "application": {
            "title": openapi.get("info", {}).get("title"),
            "version": openapi.get("info", {}).get("version"),
            "openapi_version": openapi.get("openapi"),
        },
        "summary": {
            "api_operations": len(route_entries),
            "top_level_route_count": len(application.routes),
            "top_level_route_types": dict(sorted(route_type_counts.items())),
            "registered_router_sources": [name for name, _router in _registered_router_sources(application)],
            "documented_api_operations": len(documented_operations),
            "api_paths": len({item["path"] for item in route_entries}),
            "mutating_operations": sum(item["mutating"] for item in route_entries),
            "routes_not_in_openapi": sum(not item["include_in_schema"] for item in route_entries),
            "duplicate_route_keys": sum(count - 1 for count in route_keys.values() if count > 1),
            "missing_from_inventory": len(missing_from_inventory),
            "included_routes_not_documented": len(not_documented),
            "missing_operation_ids": len(missing_operation_ids),
            "duplicate_operation_ids": len(duplicate_operation_ids),
            "missing_success_responses": len(missing_success_responses),
            "integer_path_parameters_without_positive_minimum": len(path_id_gaps),
            "limit_parameters_without_explicit_bounds": len(limit_gaps),
            "mutating_operations_without_request_body": len(mutations_without_body),
        },
        "findings": {
            "missing_from_inventory": missing_from_inventory,
            "included_routes_not_documented": not_documented,
            "missing_operation_ids": missing_operation_ids,
            "duplicate_operation_ids": duplicate_operation_ids,
            "missing_success_responses": missing_success_responses,
            "integer_path_parameters_without_positive_minimum": sorted(path_id_gaps),
            "limit_parameters_without_explicit_bounds": sorted(limit_gaps),
            "mutating_operations_without_request_body": sorted(mutations_without_body),
        },
        "routes": route_entries,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Export a read-only FastAPI API contract inventory.")
    parser.add_argument("--output", type=Path, default=Path("api-contract-inventory.json"))
    args = parser.parse_args()
    inventory = build_api_contract_inventory()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(inventory, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(inventory["summary"], ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
