"""Cloud Quota-owned loopback boundary for its optional HTTP API."""
from __future__ import annotations

import ipaddress

from fastapi import HTTPException, Request


def require_loopback_client(request: Request) -> None:
    """Reject missing or non-loopback peers without Host middleware."""
    if request.client is None:
        raise HTTPException(status_code=403, detail="Cloud Quota API is available from localhost only.")
    try:
        loopback = ipaddress.ip_address(request.client.host).is_loopback
    except ValueError:
        loopback = False
    if not loopback:
        raise HTTPException(status_code=403, detail="Cloud Quota API is available from localhost only.")
