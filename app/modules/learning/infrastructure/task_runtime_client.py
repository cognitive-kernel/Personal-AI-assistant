"""Learning-owned loopback HTTP client for Task Runtime task-to-job lookup."""
from __future__ import annotations

import ipaddress
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from typing import Any

_TIMEOUT_SECONDS = 4.0
_MAX_BYTES = 1024 * 1024
_PAGE_SIZE = 100
_MAX_PAGES = 20


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str | None:
    try:
        parsed = urlsplit(os.environ.get("TASK_RUNTIME_API_BASE_URL", "").strip())
        hostname = parsed.hostname
        port = parsed.port
        if (
            parsed.scheme not in {"http", "https"} or not hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or parsed.path not in {"", "/"}
            or port == 0
        ):
            return None
        try:
            loopback = ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            loopback = hostname.casefold() == "localhost"
        if not loopback:
            return None
        return f"{parsed.scheme}://{parsed.netloc}"
    except ValueError:
        return None


def list_tasks(*, limit: int = 2000) -> list[dict[str, Any]]:
    """Return bounded task records; unavailable Task Runtime degrades to no usage metrics."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 2000:
        return []
    base = _origin()
    if base is None:
        return []
    token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
    tasks: list[dict[str, Any]] = []
    cursor: str | None = None
    opener = build_opener(_NoRedirect())
    try:
        for _page in range(_MAX_PAGES):
            params = {"limit": str(_PAGE_SIZE)}
            if cursor:
                params["cursor"] = cursor
            request = Request(
                f"{base}/api/tasks?{urlencode(params)}",
                headers={
                    "Accept": "application/json",
                    "X-Contract-Version": "1",
                    **({"Authorization": f"Bearer {token}"} if token else {}),
                },
                method="GET",
            )
            with opener.open(request, timeout=_TIMEOUT_SECONDS) as response:
                raw = response.read(_MAX_BYTES + 1)
            if len(raw) > _MAX_BYTES:
                return []
            envelope = json.loads(raw.decode("utf-8"))
            if (
                not isinstance(envelope, dict)
                or set(envelope) != {"tasks", "next_cursor", "has_more"}
                or not isinstance(envelope["tasks"], list)
                or len(envelope["tasks"]) > _PAGE_SIZE
                or not isinstance(envelope["has_more"], bool)
                or (envelope["next_cursor"] is not None and not isinstance(envelope["next_cursor"], str))
            ):
                return []
            for item in envelope["tasks"]:
                if (
                    not isinstance(item, dict)
                    or isinstance(item.get("id"), bool) or not isinstance(item.get("id"), int)
                    or item["id"] < 1
                    or not isinstance(item.get("task_type"), str)
                    or not isinstance(item.get("payload"), dict)
                ):
                    return []
                tasks.append(dict(item))
                if len(tasks) >= limit:
                    return tasks
            next_cursor = envelope["next_cursor"]
            if not envelope["has_more"]:
                return tasks
            if not isinstance(next_cursor, str) or not next_cursor or next_cursor == cursor:
                return []
            cursor = next_cursor
        return tasks if not cursor else []
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError, json.JSONDecodeError):
        return []
