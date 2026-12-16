from __future__ import annotations

import ast
from pathlib import Path

import pytest

from task_runtime.scripts.external_worker import _loopback_host, _port


def test_external_worker_entrypoint_has_no_host_or_sibling_imports():
    source = Path(__file__).parents[1] / "scripts" / "external_worker.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    assert not any(name == "app.host" or name.startswith("app.host.") for name in imported)
    assert not any(name.startswith("app.modules.") for name in imported)


@pytest.mark.parametrize("host", ["127.0.0.1", "::1", "localhost"])
def test_external_worker_accepts_loopback_hosts(host):
    assert _loopback_host(host) == host


@pytest.mark.parametrize("host", ["0.0.0.0", "192.0.2.1", "example.com", ""])
def test_external_worker_rejects_non_loopback_hosts(host):
    with pytest.raises(ValueError, match="loopback"):
        _loopback_host(host)


@pytest.mark.parametrize(("raw", "expected"), [("1", 1), ("8081", 8081), ("65535", 65535)])
def test_external_worker_validates_port(raw, expected):
    assert _port(raw) == expected


@pytest.mark.parametrize("raw", ["0", "65536", "abc", "", "-1"])
def test_external_worker_rejects_invalid_port(raw):
    with pytest.raises(ValueError, match="1 to 65535"):
        _port(raw)
