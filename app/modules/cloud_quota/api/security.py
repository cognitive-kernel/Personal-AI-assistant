"""Cloud Quota-owned loopback, same-origin and optional bearer-token boundary."""
from __future__ import annotations

import hmac
import ipaddress
import os

from fastapi import HTTPException, Request


def require_loopback_client(request: Request) -> None:
    """Reject remote peers, cross-origin browser requests and invalid bearer tokens."""
    if request.client is None:
        raise HTTPException(status_code=403, detail="Cloud Quota API is available from localhost only.")
    try:
        if not ipaddress.ip_address(request.client.host).is_loopback:
            raise HTTPException(status_code=403, detail="Cloud Quota API is available from localhost only.")
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Cloud Quota API is available from localhost only.") from exc

    try:
        host = request.url.hostname
        port = request.url.port
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Invalid local Host header.") from exc
    if port is not None and not 1 <= port <= 65535:
        raise HTTPException(status_code=403, detail="Invalid local Host header.")
    if not isinstance(host, str) or host.casefold() not in {"localhost", "127.0.0.1", "::1", "testserver"}:
        raise HTTPException(status_code=403, detail="Cloud Quota API is available from localhost only.")

    origin = request.headers.get("origin")
    if origin is not None:
        expected = f"{request.url.scheme}://{request.headers.get('host', '')}"
        if not hmac.compare_digest(origin.rstrip("/").casefold(), expected.rstrip("/").casefold()):
            raise HTTPException(status_code=403, detail="Cross-origin Cloud Quota API requests are not allowed.")

    token = os.environ.get("CLOUD_QUOTA_API_TOKEN", "").strip()
    if token and not hmac.compare_digest(
        request.headers.get("authorization", ""),
        f"Bearer {token}",
    ):
        raise HTTPException(status_code=401, detail="Cloud Quota API authentication failed.")
