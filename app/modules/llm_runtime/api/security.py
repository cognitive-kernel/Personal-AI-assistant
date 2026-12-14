"""LLM Runtime-owned loopback and optional bearer-token boundary."""
from __future__ import annotations

import hmac
import ipaddress
import os

from fastapi import HTTPException, Request


def _remote_token() -> str | None:
    if os.getenv("LLM_RUNTIME_ALLOW_REMOTE", "").strip() != "1":
        return None
    token = os.getenv("LLM_RUNTIME_API_TOKEN", "").strip()
    return token if len(token) >= 32 else None


def require_loopback_client(request: Request) -> None:
    """Permit loopback peers; remote peers need an explicitly enabled bearer token."""
    client = request.client
    if client is not None:
        try:
            if ipaddress.ip_address(client.host).is_loopback:
                return
        except ValueError:
            pass
    expected = _remote_token()
    authorization = request.headers.get("authorization", "")
    supplied = authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
    if expected and supplied and hmac.compare_digest(supplied, expected):
        return
    raise HTTPException(status_code=403, detail="LLM Runtime API requires a loopback peer or valid bearer token.")
