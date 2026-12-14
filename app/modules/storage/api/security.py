"""Storage-owned loopback boundary for the standalone backup API."""
from __future__ import annotations

import ipaddress

from fastapi import HTTPException, Request


def require_loopback_client(request: Request) -> None:
    if request.client is None:
        raise HTTPException(status_code=403, detail="Storage API is available from localhost only.")
    try:
        loopback = ipaddress.ip_address(request.client.host).is_loopback
    except ValueError:
        loopback = False
    if not loopback:
        raise HTTPException(status_code=403, detail="Storage API is available from localhost only.")
