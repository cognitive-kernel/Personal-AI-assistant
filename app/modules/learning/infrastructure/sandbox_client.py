"""Learning-owned HTTP client for the optional Sandbox consent/runtime API."""
from __future__ import annotations

import ipaddress
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from typing import Any

_TIMEOUT_SECONDS = 4.0
_MAX_BYTES = 65536


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str | None:
    try:
        parsed = urlsplit(os.environ.get("SANDBOX_API_BASE_URL", "").strip())
        hostname = parsed.hostname
        port = parsed.port
        if (
            parsed.scheme not in {"http", "https"} or not hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or parsed.path not in {"", "/"}
            or port == 0
        ):
            return None
        try:
            loopback = ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            loopback = hostname.casefold() == "localhost"
        return f"{parsed.scheme}://{parsed.netloc}" if loopback else None
    except ValueError:
        return None


def execution_status() -> dict[str, bool]:
    """Return fail-closed Sandbox readiness; unavailable/disabled Sandbox is non-fatal."""
    base = _origin()
    if base is None:
        return {"available": False, "consent_enabled": False, "runtime_configured": False, "execution_enabled": False}
    token = os.environ.get("SANDBOX_API_TOKEN", "").strip()
    request = Request(
        f"{base}/api/sandbox/consent",
        headers={
            "Accept": "application/json",
            "X-Contract-Version": "1",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
        method="GET",
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raise ValueError("Sandbox status response exceeded the size limit.")
        envelope: Any = json.loads(raw.decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, UnicodeError, ValueError, TypeError, json.JSONDecodeError):
        return {"available": False, "consent_enabled": False, "runtime_configured": False, "execution_enabled": False}
    consent = envelope.get("consent") if isinstance(envelope, dict) else None
    if (
        not isinstance(envelope, dict)
        or envelope.get("contract_version") != 1
        or not isinstance(consent, dict)
        or type(consent.get("enabled")) is not bool
        or type(envelope.get("runtime_configured")) is not bool
        or type(envelope.get("execution_enabled")) is not bool
        or envelope["execution_enabled"] is not (consent["enabled"] and envelope["runtime_configured"])
    ):
        return {"available": False, "consent_enabled": False, "runtime_configured": False, "execution_enabled": False}
    return {
        "available": True,
        "consent_enabled": consent["enabled"],
        "runtime_configured": envelope["runtime_configured"],
        "execution_enabled": envelope["execution_enabled"],
    }
