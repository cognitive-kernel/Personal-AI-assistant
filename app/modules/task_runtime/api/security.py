"""Task Runtime-owned loopback and optional bearer authentication."""
from __future__ import annotations

import hmac
import ipaddress
import os

from fastapi import Header, HTTPException, Request


def require_loopback_client(
    request: Request,
    authorization: str | None = Header(default=None),
) -> None:
    host = request.client.host if request.client is not None else None
    try:
        allowed = bool(host) and ipaddress.ip_address(host).is_loopback
    except ValueError:
        allowed = False
    if not allowed:
        raise HTTPException(
            status_code=403,
            detail="Task management is available from localhost only.",
        )
    expected_token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
    if expected_token:
        supplied_token = (authorization or "").removeprefix("Bearer ").strip()
        if not hmac.compare_digest(supplied_token, expected_token):
            raise HTTPException(status_code=401, detail="Invalid Task Runtime API token.")
