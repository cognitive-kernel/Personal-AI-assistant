"""Sandbox-owned loopback authentication for its optional HTTP API."""
import ipaddress

from fastapi import HTTPException


def is_loopback_host(host: str | None) -> bool:
    if not host:
        return False
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def require_loopback_client(request) -> None:
    host = request.client.host if request.client is not None else None
    if not is_loopback_host(host):
        raise HTTPException(
            status_code=403,
            detail="Sandbox API is available from localhost only.",
        )
