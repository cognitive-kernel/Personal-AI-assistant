"""Research-owned loopback authentication policy."""
import ipaddress

from fastapi import HTTPException


def require_loopback_client(request) -> None:
    host = request.client.host if request.client is not None else None
    try:
        allowed = bool(host) and ipaddress.ip_address(host).is_loopback
    except ValueError:
        allowed = False
    if not allowed:
        raise HTTPException(
            status_code=403,
            detail="Research API is available from localhost only.",
        )
