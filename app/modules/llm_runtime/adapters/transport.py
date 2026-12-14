"""Host-independent bounded JSON transport for local LLM provider APIs."""
from __future__ import annotations

import http.client
import json
import socket
import threading
import urllib.error
import urllib.request
from typing import Any, Callable, Collection


class ProviderTransportError(RuntimeError):
    """Transport failure with an explicit retry classification."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = bool(retryable)


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Never follow provider redirects; they can escape a trusted local endpoint."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_json(
    base_url: str,
    path: str,
    payload: dict[str, Any] | None = None,
    timeout: float = 120,
    *,
    inference_paths: Collection[str] = (),
    inference_lock: threading.Lock | threading.RLock | None = None,
    before_inference: Callable[[], None] | None = None,
    max_response_bytes: int = 8 * 1024 * 1024,
) -> dict[str, Any]:
    """Perform one bounded JSON request with proxy and redirect protections.

    Host-specific resource checks and process-wide inference serialization are
    injected as callbacks/locks. The package itself has no Host dependency.
    """
    if not isinstance(base_url, str) or not base_url or not base_url.startswith(("http://", "https://")):
        raise ProviderTransportError("Provider base URL is invalid.")
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
        raise ProviderTransportError("Provider API path is invalid.")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ProviderTransportError("Provider request timeout is invalid.")
    if isinstance(max_response_bytes, bool) or not isinstance(max_response_bytes, int) or max_response_bytes <= 0:
        raise ProviderTransportError("Provider response size limit is invalid.")
    request = urllib.request.Request(
        base_url.rstrip("/") + path,
        data=None if payload is None else json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="GET" if payload is None else "POST",
    )

    def perform_request() -> dict[str, Any]:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            _NoRedirectHandler(),
        )
        with opener.open(request, timeout=float(timeout)) as response:
            body = response.read(max_response_bytes + 1)
        if len(body) > max_response_bytes:
            raise ProviderTransportError("Provider response exceeded the configured size limit.")
        result = json.loads(body.decode("utf-8"))
        if not isinstance(result, dict):
            raise ProviderTransportError("Unexpected provider response shape.")
        return result

    try:
        if path in inference_paths:
            if inference_lock is None:
                raise ProviderTransportError("Inference requests require an explicit lock.")
            acquired = inference_lock.acquire(timeout=max(1.0, float(timeout)))
            if not acquired:
                raise ProviderTransportError("Timed out waiting for the local inference budget.", retryable=True)
            try:
                if before_inference is not None:
                    before_inference()
                return perform_request()
            finally:
                inference_lock.release()
        return perform_request()
    except ProviderTransportError:
        raise
    except urllib.error.HTTPError as exc:
        retryable_statuses = {408, 425, 429, 500, 502, 503, 504}
        if 300 <= exc.code < 400:
            message = f"Provider request failed: HTTP {exc.code}."
        else:
            message = f"Provider returned HTTP {exc.code}."
        raise ProviderTransportError(message, retryable=exc.code in retryable_statuses) from exc
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError, http.client.HTTPException, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ProviderTransportError(
            f"Provider request failed: {type(exc).__name__}", retryable=True
        ) from exc
