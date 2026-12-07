"""Loopback-only authentication policy owned by Autonomous Engineering."""
import ipaddress

from fastapi import HTTPException, Request


def require_loopback_client(request: Request) -> None:
    """Reject remote requests until the module exposes an authenticated remote API."""
    if request.client is None:
        raise HTTPException(
            status_code=403,
            detail="Autonomous Engineering is available from localhost only.",
        )
    try:
        is_loopback = ipaddress.ip_address(request.client.host).is_loopback
    except ValueError:
        is_loopback = False
    if not is_loopback:
        raise HTTPException(
            status_code=403,
            detail="Autonomous Engineering is available from localhost only.",
        )
