"""Host-owned ASGI HTTP transport for the monolithic Task Runtime deployment."""
from __future__ import annotations

import asyncio
from io import BytesIO
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlsplit


from ....modules.learning.infrastructure import task_runtime_client


def configure_task_runtime_http_transport(app: Any) -> None:
    """Connect Learning's versioned HTTP client to Task Runtime over ASGI.

    This is an HTTP-protocol bridge for the single-process deployment. Learning
    still owns URL construction, request serialization, contract validation and
    fallback behavior; this adapter supplies only the HTTP transport. Separate
    deployments use TASK_RUNTIME_API_BASE_URL and the normal network transport.
    """
    if app is None or not callable(getattr(app, "__call__", None)):
        raise TypeError("app must be an ASGI application.")
    try:
        import httpx
    except ImportError:
        # The ASGI bridge is optional; separately deployed Task Runtime uses TCP HTTP.
        task_runtime_client.configure_http_transport(None)
        return

    def send(request: Any, timeout: float):
        parsed = urlsplit(request.full_url)
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query

        async def dispatch():
            transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 12345))
            async with httpx.AsyncClient(
                transport=transport,
                base_url="http://127.0.0.1",
                follow_redirects=False,
                timeout=timeout,
            ) as client:
                response = await client.request(
                    request.get_method(),
                    path,
                    headers=dict(request.header_items()),
                    content=request.data,
                )
                return response.status_code, dict(response.headers), response.content

        status, headers, body = asyncio.run(dispatch())
        if status >= 300:
            raise HTTPError(
                request.full_url,
                status,
                "Task Runtime ASGI HTTP request failed",
                headers,
                BytesIO(body),
            )
        return BytesIO(body)

    task_runtime_client.configure_http_transport(send)
