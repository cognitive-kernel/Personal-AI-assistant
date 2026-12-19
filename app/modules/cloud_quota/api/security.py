"""Cloud Quota-owned loopback, same-origin and optional bearer-token boundary."""
from __future__ import annotations

import hmac
import ipaddress
import os
from urllib.parse import urlsplit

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

    authority = request.headers.get("host", "")
    try:
        parsed_authority = urlsplit(f"{request.url.scheme}://{authority}")
        host = parsed_authority.hostname
        port = parsed_authority.port
    except ValueError as exc:
        raise HTTPException(status_code=403, detail="Invalid local Host header.") from exc
    if (
        not authority
        or parsed_authority.netloc != authority
        or parsed_authority.path
        or parsed_authority.query
        or parsed_authority.fragment
        or parsed_authority.username is not None
        or parsed_authority.password is not None
        or authority.endswith(":")
        or (port is not None and not 1 <= port <= 65535)
    ):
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
