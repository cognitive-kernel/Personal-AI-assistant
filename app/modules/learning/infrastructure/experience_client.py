"""Learning-owned loopback HTTP client for the optional Experience records API."""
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
_PATH = "/api/experiences"


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str | None:
    try:
        parsed = urlsplit(os.environ.get("EXPERIENCE_API_BASE_URL", "").strip())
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
        return f"{parsed.scheme}://{parsed.netloc}" if loopback else None
    except ValueError:
        return None


def search_relevant_failures(query: str, *, limit: int = 3) -> list[dict[str, Any]]:
    """Fetch bounded Experience failure warnings; unavailable service yields no warnings."""
    if not isinstance(query, str) or not query.strip() or len(query) > 300 or isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 3:
        return []
    base = _origin()
    if base is None:
        return []
    token = os.environ.get("EXPERIENCE_API_TOKEN", "").strip()
    request = Request(
        f"{base}{_PATH}/failures/search?{urlencode({'query': query[:300], 'limit': limit})}",
        headers={"Accept": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})},
        method="GET",
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            return []
        envelope = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, TimeoutError, ValueError):
        return []
    items = envelope.get("items") if isinstance(envelope, dict) else None
    if not isinstance(envelope, dict) or envelope.get("contract_version") != 1 or not isinstance(items, list) or len(items) > limit:
        return []
    return [dict(item) for item in items if isinstance(item, dict)] if all(isinstance(item, dict) for item in items) else []


def list_experiences(*, status: str, limit: int = 200) -> list[dict[str, Any]]:
    """Return bounded Experience records; unavailable service yields no evidence."""
    if status != "verified" or isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
        return []
    base = _origin()
    if base is None:
        return []
    query = urlencode({"status": status, "limit": limit})
    token = os.environ.get("EXPERIENCE_API_TOKEN", "").strip()
    request = Request(
        f"{base}{_PATH}?{query}",
        headers={
            "Accept": "application/json",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
        method="GET",
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            return []
        envelope = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, TimeoutError, ValueError):
        return []
    items = envelope.get("items") if isinstance(envelope, dict) else None
    if not isinstance(items, list) or len(items) > limit:
        return []
    for item in items:
        if (
            not isinstance(item, dict)
            or isinstance(item.get("id"), bool) or not isinstance(item.get("id"), int) or item["id"] < 1
            or item.get("status") != "verified"
            or not isinstance(item.get("topic"), str)
            or not isinstance(item.get("problem"), str)
        ):
            return []
    return [dict(item) for item in items]


class ExperienceWriteUnavailable(RuntimeError):
    """The optional Experience API could not durably accept a Learning warning."""


def record_failure_warning(
    *, topic: str, problem: str, hypothesis: str, status: str,
    test_plan: list[dict[str, Any]], test_results: list[dict[str, Any]],
    takeaway: str, related_knowledge_id: int | None,
    related_consensus_id: int | None, failure_sha256: str,
    task_contract: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Persist an immutable failed/review warning through Experience contract v1."""
    if status != "failed":
        raise ValueError("Learning may create only failed warning records.")
    base = _origin()
    if base is None:
        raise ExperienceWriteUnavailable("Experience API is not configured on a loopback origin.")
    payload = {
        "contract_version": 1,
        "topic": topic,
        "problem": problem,
        "hypothesis": hypothesis,
        "status": status,
        "test_plan": test_plan,
        "test_results": test_results,
        "takeaway": takeaway,
        "related_knowledge_id": related_knowledge_id,
        "related_consensus_id": related_consensus_id,
        "failure_sha256": failure_sha256,
        "task": task_contract,
    }
    token = os.environ.get("EXPERIENCE_API_TOKEN", "").strip()
    request = Request(
        f"{base}{_PATH}/failure-warnings",
        data=json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
        method="POST",
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raise ExperienceWriteUnavailable("Experience API response exceeded the size limit.")
        envelope = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, TimeoutError, ValueError) as exc:
        raise ExperienceWriteUnavailable("Experience API could not persist the Learning warning.") from exc
    if (
        not isinstance(envelope, dict)
        or envelope.get("contract_version") != 1
        or isinstance(envelope.get("experience_id"), bool)
        or not isinstance(envelope.get("experience_id"), int)
        or envelope["experience_id"] < 1
        or type(envelope.get("created")) is not bool
        or envelope.get("failure_sha256") != failure_sha256
    ):
        raise ExperienceWriteUnavailable("Experience API returned an invalid warning response.")
    return {
        "experience_id": envelope["experience_id"],
        "created": envelope["created"],
        "failure_sha256": failure_sha256,
    }
