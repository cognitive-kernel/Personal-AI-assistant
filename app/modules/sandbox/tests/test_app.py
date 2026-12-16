import sys
from types import SimpleNamespace

import pytest

from sandbox_runner.api import app as sandbox_app


def test_standalone_main_binds_to_loopback(monkeypatch):
    captured = {}
    monkeypatch.setitem(
        sys.modules,
        "uvicorn",
        SimpleNamespace(run=lambda application, **kwargs: captured.update({"app": application, **kwargs})),
    )
    monkeypatch.setenv("SANDBOX_API_HOST", "127.0.0.1")
    monkeypatch.setenv("SANDBOX_API_PORT", "8021")
    monkeypatch.setenv("SANDBOX_API_LOG_LEVEL", "warning")

    sandbox_app.main()

    assert captured["host"] == "127.0.0.1"
    assert captured["port"] == 8021
    assert captured["log_level"] == "warning"
    assert "/healthz" in captured["app"].openapi()["paths"]
    assert "/api/sandbox/consent" in captured["app"].openapi()["paths"]


@pytest.mark.parametrize("host", ["0.0.0.0", "192.0.2.10", "::"])
def test_standalone_main_rejects_non_loopback_bind(monkeypatch, host):
    monkeypatch.setitem(
        sys.modules,
        "uvicorn",
        SimpleNamespace(run=lambda *_args, **_kwargs: pytest.fail("server must not start")),
    )
    monkeypatch.setenv("SANDBOX_API_HOST", host)

    with pytest.raises(SystemExit, match="loopback"):
        sandbox_app.main()


def test_standalone_main_rejects_invalid_port(monkeypatch):
    monkeypatch.setitem(
        sys.modules,
        "uvicorn",
        SimpleNamespace(run=lambda *_args, **_kwargs: pytest.fail("server must not start")),
    )
    monkeypatch.setenv("SANDBOX_API_HOST", "127.0.0.1")
    monkeypatch.setenv("SANDBOX_API_PORT", "70000")

    with pytest.raises(SystemExit, match="between 1 and 65535"):
        sandbox_app.main()


def test_standalone_main_rejects_non_numeric_host(monkeypatch):
    monkeypatch.setitem(
        sys.modules,
        "uvicorn",
        SimpleNamespace(run=lambda *_args, **_kwargs: pytest.fail("server must not start")),
    )
    monkeypatch.setenv("SANDBOX_API_HOST", "localhost")

    with pytest.raises(SystemExit, match="must be an IP address"):
        sandbox_app.main()
