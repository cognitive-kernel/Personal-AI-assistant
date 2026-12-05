"""Learning-owned loopback HTTP client for the Learning reviewer contract v1."""
from __future__ import annotations

import ipaddress
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from typing import Any

_BASE = "/api/learning/v1"
_TIMEOUT_SECONDS = 15.0
_MAX_BYTES = 512 * 1024
_REQUIRED = ("content", "model", "provider_id", "digest", "model_id", "reviewer_id")


class ReviewerUnavailable(RuntimeError):
    """Learning reviewer API is disabled or unavailable."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str | None:
    try:
        parsed = urlsplit(os.environ.get("LEARNING_API_BASE_URL", "").strip())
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


def _open(request: Request) -> dict[str, Any] | None:
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            return None
        value = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, TimeoutError, ValueError):
        return None
    return value if isinstance(value, dict) and value.get("contract_version") == 1 else None


def _headers() -> dict[str, str]:
    token = os.environ.get("LEARNING_API_TOKEN", "").strip()
    return {
        "Accept": "application/json",
        **({"Authorization": f"Bearer {token}"} if token else {}),
    }


def list_reviewers() -> list[dict[str, str]]:
    base = _origin()
    if base is None:
        return []
    value = _open(Request(base + _BASE + "/reviewers", headers=_headers(), method="GET"))
    reviewers = value.get("reviewers") if isinstance(value, dict) else None
    if not isinstance(reviewers, list) or len(reviewers) > 2:
        return []
    required = ("reviewer_id", "model_id", "digest", "provider_id", "model", "kind")
    safe: list[dict[str, str]] = []
    for reviewer in reviewers:
        if not isinstance(reviewer, dict) or any(
            not isinstance(reviewer.get(key), str) or not reviewer[key].strip()
            for key in required
        ):
            return []
        safe.append({key: reviewer[key][:300] for key in required})
    return safe


def run_reviewer(reviewer_id: str, prompt: str, *, system_prompt: str) -> dict[str, Any]:
    base = _origin()
    if (
        base is None or not isinstance(reviewer_id, str) or not reviewer_id.strip()
        or len(reviewer_id) > 300 or not isinstance(prompt, str) or not prompt.strip()
        or len(prompt) > 20000 or not isinstance(system_prompt, str)
        or not system_prompt.strip() or len(system_prompt) > 3000
    ):
        raise ReviewerUnavailable("Learning reviewer request is disabled or invalid.")
    headers = _headers()
    headers["Content-Type"] = "application/json"
    request = Request(
        base + _BASE + "/reviewers/run",
        data=json.dumps({
            "contract_version": 1, "reviewer_id": reviewer_id,
            "prompt": prompt, "system_prompt": system_prompt,
        }, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    value = _open(request)
    result = value.get("result") if isinstance(value, dict) else None
    if not isinstance(result, dict) or any(
        not isinstance(result.get(key), str) or not result[key].strip()
        for key in _REQUIRED
    ) or len(result["content"]) > 12000:
        raise ReviewerUnavailable("Learning reviewer API returned an invalid response.")
    return {key: result.get(key) for key in (*_REQUIRED, "usage", "system_fingerprint")}
