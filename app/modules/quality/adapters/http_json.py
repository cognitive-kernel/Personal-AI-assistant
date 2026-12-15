"""Bounded, redirect-resistant HTTP/JSON clients for the Quality v1 contracts."""
from __future__ import annotations

import ipaddress
import json
from http.client import HTTPException
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class IntegrationError(RuntimeError):
    """An external Quality integration could not satisfy its JSON contract."""


class _RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class JsonHttpClient:
    def __init__(self, endpoint: str, *, timeout: float = 15.0) -> None:
        if not isinstance(endpoint, str) or not endpoint or endpoint != endpoint.strip():
            raise ValueError("endpoint must be a non-empty absolute HTTP(S) URL")
        try:
            parsed = urlsplit(endpoint)
            hostname = parsed.hostname
            _ = parsed.port
        except ValueError as exc:
            raise ValueError("endpoint contains an invalid host or port") from exc
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.netloc
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("endpoint must be an absolute HTTP(S) URL without credentials, query, or fragment")
        if parsed.scheme == "http":
            try:
                loopback = ipaddress.ip_address(hostname).is_loopback
            except ValueError:
                loopback = hostname.lower() == "localhost"
            if not loopback:
                raise ValueError("plain HTTP endpoints are allowed only on loopback; use HTTPS for remote hosts")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 0 < timeout <= 120:
            raise ValueError("timeout must be greater than 0 and at most 120 seconds")
        self.endpoint = endpoint
        self.timeout = float(timeout)

    def request(
        self,
        *,
        method: str = "POST",
        payload: dict[str, Any] | None = None,
        contract: str | None = None,
    ) -> Any:
        method = method.upper()
        if method not in {"GET", "POST"}:
            raise ValueError("HTTP method must be GET or POST")
        if payload is not None and not isinstance(payload, dict):
            raise ValueError("payload must be an object")
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {"Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if contract:
            headers["X-Quality-Contract"] = contract
        request = Request(self.endpoint, data=body, method=method, headers=headers)
        try:
            # Do not follow redirects: the configured endpoint is the only permitted destination.
            opener = build_opener(_RejectRedirects())
            with opener.open(request, timeout=self.timeout) as response:
                raw = response.read(2_000_001)
        except (HTTPError, URLError, TimeoutError, OSError, HTTPException) as exc:
            raise IntegrationError(f"HTTP integration failed ({type(exc).__name__})") from exc
        if len(raw) > 2_000_000:
            raise IntegrationError("HTTP integration response exceeded 2 MB")
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise IntegrationError("HTTP integration returned invalid JSON") from exc


class HttpAnswerGenerator:
    """POST a prompt and require a non-empty answer string."""

    def __init__(self, endpoint: str, *, timeout: float = 60.0) -> None:
        self.client = JsonHttpClient(endpoint, timeout=timeout)

    def __call__(self, prompt: str) -> str:
        result = self.client.request(payload={"contract": "quality.answer.v1", "prompt": prompt})
        answer = result.get("answer") if isinstance(result, dict) else None
        if not isinstance(answer, str) or not answer.strip():
            raise IntegrationError("answer endpoint response must contain a non-empty string 'answer'")
        return answer


class HttpAuditLookup:
    """POST a question; a missing audit record is represented by JSON null."""

    def __init__(self, endpoint: str, *, timeout: float = 15.0) -> None:
        self.client = JsonHttpClient(endpoint, timeout=timeout)

    def __call__(self, question: str) -> dict[str, Any] | None:
        result = self.client.request(payload={"contract": "quality.audit.v1", "question": question})
        if result is None:
            return None
        if not isinstance(result, dict):
            raise IntegrationError("audit endpoint response must be an object or null")
        return result


class HttpModelInventory:
    """GET a model inventory object containing a 'models' list (or a bare list)."""

    def __init__(self, endpoint: str, *, timeout: float = 15.0) -> None:
        self.client = JsonHttpClient(endpoint, timeout=timeout)

    def __call__(self) -> list[dict[str, Any]]:
        result = self.client.request(method="GET", contract="quality.models.v1")
        models = result.get("models") if isinstance(result, dict) else result
        if not isinstance(models, list) or any(not isinstance(item, dict) for item in models):
            raise IntegrationError("model inventory response must be a list of objects")
        return models
