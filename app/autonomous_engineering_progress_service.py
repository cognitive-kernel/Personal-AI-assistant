"""GitHub-backed run-progress enrichment and its bounded cache owner.

This application service owns the mutable progress cache. The FastAPI facade
may expose a compatibility alias, but must not construct or mutate a second
cache.
"""
from __future__ import annotations

import json
import re
import threading
import time
from typing import Any, Callable

from . import autonomous_engineering_progress_projection as _progress_projection


_RUN_PROGRESS_CACHE: dict[str, Any] = {}
_RUN_PROGRESS_CACHE_LOCK = threading.Lock()
_RUN_ID_PATTERN = re.compile(r"[1-9][0-9]{0,19}")
_RUN_ATTEMPT_PATTERN = re.compile(r"[1-9][0-9]{0,9}")
_CACHE_TTL_SECONDS = 12.0


def enrich_progress_from_github(
    current: dict[str, Any] | None,
    *,
    repository: Callable[[], str],
    which: Callable[[str], str | None],
    run_command: Callable[..., Any],
    cache: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Add the matching workflow-attempt activity without owning UI state."""
    if not isinstance(current, dict):
        return current

    run_id = str(current.get("run_id", ""))
    attempt = str(current.get("run_attempt", "1"))
    if not _RUN_ID_PATTERN.fullmatch(run_id) or not _RUN_ATTEMPT_PATTERN.fullmatch(attempt):
        return current

    repo = repository()
    identity = (repo, run_id, attempt)
    now = time.monotonic()
    target_cache = _RUN_PROGRESS_CACHE if cache is None else cache

    with _RUN_PROGRESS_CACHE_LOCK:
        cached = target_cache.get("jobs")
        if cached and cached[0] == identity and now - cached[1] < _CACHE_TTL_SECONDS:
            return _progress_projection.enrich_progress_payload(current, cached[2])

    gh = which("gh")
    if not gh:
        return current

    result = run_command(
        [gh, "api", f"repos/{repo}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100"],
        timeout=8,
    )
    if not result or result.returncode != 0:
        return current

    try:
        payload = json.loads(result.stdout)
        jobs = payload.get("jobs", []) if isinstance(payload, dict) else []
    except (TypeError, ValueError, AttributeError):
        return current
    if not isinstance(jobs, list) or not jobs:
        return current

    with _RUN_PROGRESS_CACHE_LOCK:
        target_cache["jobs"] = (identity, now, jobs)

    return _progress_projection.enrich_progress_payload(current, jobs)
