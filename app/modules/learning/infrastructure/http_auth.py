"""Learning-owned loopback authentication for its local HTTP API."""
from __future__ import annotations

import ipaddress

from fastapi import HTTPException, Request


def require_loopback_client(request: Request) -> None:
    """Reject non-loopback callers without depending on Host route helpers."""
    if request.client is None:
        raise HTTPException(status_code=403, detail="Learning API is available from localhost only.")
    try:
        is_loopback = ipaddress.ip_address(request.client.host).is_loopback
    except ValueError:
        is_loopback = False
    if not is_loopback:
        raise HTTPException(status_code=403, detail="Learning API is available from localhost only.")


__all__ = ["require_loopback_client"]
