"""Loopback-only authentication policy owned by Autonomous Engineering."""
import ipaddress

from fastapi import Request


def is_loopback_client_host(host: str | None) -> bool:
    """Return whether a peer host is a literal loopback IP address."""
    if not host:
        return False
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def require_loopback_client(request: Request) -> None:
    """Reject remote requests until the module exposes an authenticated remote API."""
    from fastapi import HTTPException

    host = request.client.host if request.client is not None else None
    if not is_loopback_client_host(host):
        raise HTTPException(
            status_code=403,
            detail="Autonomous Engineering is available from localhost only.",
        )
