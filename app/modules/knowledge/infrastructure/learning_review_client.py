"""Knowledge-owned HTTP client for the optional Learning reviewer contract v1."""
from __future__ import annotations

import ipaddress
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from typing import Any

_BASE = "/api/learning/v1"
_TIMEOUT_SECONDS = 45.0
_MAX_BYTES = 1024 * 1024


class LearningReviewUnavailable(RuntimeError):
    """The optional Learning reviewer service is unavailable or invalid."""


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


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _request(path: str, *, payload: dict[str, Any] | None = None) -> dict[str, Any] | None:
    base = _origin()
    if base is None:
        return None
    token = os.environ.get("LEARNING_API_TOKEN", "").strip()
    request = Request(
        base + _BASE + path,
        data=(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
              if payload is not None else None),
        headers={
            "Accept": "application/json",
            **({"Content-Type": "application/json"} if payload is not None else {}),
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
        method="POST" if payload is not None else "GET",
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            return None
        envelope = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, TimeoutError, ValueError):
        return None
    if not isinstance(envelope, dict) or envelope.get("contract_version") != 1:
        return None
    return envelope


def list_reviewers() -> list[dict[str, Any]]:
    envelope = _request("/reviewers")
    reviewers = envelope.get("reviewers") if isinstance(envelope, dict) else None
    if not isinstance(reviewers, list) or len(reviewers) > 2:
        return []
    required = {"reviewer_id", "model_id", "digest", "provider_id", "model", "kind"}
    if any(not isinstance(item, dict) or set(item) != required for item in reviewers):
        return []
    if any(any(not isinstance(item[key], str) or not item[key].strip() for key in required) for item in reviewers):
        return []
    return [dict(item) for item in reviewers]


def run_reviewer(
    reviewer: dict[str, Any], prompt: str, *, system_prompt: str,
) -> dict[str, Any]:
    reviewer_id = reviewer.get("reviewer_id") if isinstance(reviewer, dict) else None
    if (
        not isinstance(reviewer_id, str) or not reviewer_id.strip()
        or not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20000
        or not isinstance(system_prompt, str) or not system_prompt.strip() or len(system_prompt) > 3000
    ):
        raise LearningReviewUnavailable("Learning reviewer request is invalid.")
    envelope = _request("/reviewers/run", payload={
        "contract_version": 1, "reviewer_id": reviewer_id,
        "prompt": prompt, "system_prompt": system_prompt,
    })
    result = envelope.get("result") if isinstance(envelope, dict) else None
    required = {"content", "model", "provider_id", "digest", "model_id", "reviewer_id", "usage", "system_fingerprint"}
    if (
        not isinstance(result, dict) or set(result) != required
        or any(not isinstance(result[key], str) or not result[key].strip()
               for key in ("content", "model", "provider_id", "digest", "model_id", "reviewer_id"))
        or len(result.get("content", "")) > 12000
    ):
        raise LearningReviewUnavailable("Learning reviewer response is unavailable or malformed.")
    usage = result["usage"]
    if usage is not None and not isinstance(usage, dict):
        raise LearningReviewUnavailable("Learning reviewer usage metadata is malformed.")
    return dict(result)
