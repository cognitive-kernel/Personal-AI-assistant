"""Host adapter for Experience source-check history.

Domain persistence belongs to the portable Experience package. The host injects
its existing parent-record and safe-fetch capabilities at this boundary.
"""
from __future__ import annotations

from . import experience
from ... import web_sources
from ...modules.experience import source_checks as _source_checks
from ...modules.experience.source_urls import normalize_source_url as _normalized_source_url

_implementation = _source_checks
MAX_SOURCES_PER_REFRESH = _implementation.MAX_SOURCES_PER_REFRESH

import sys
sys.modules["app.experience_source_checks"] = _implementation


def refresh_experience_sources(experience_id: int):
    return _source_checks.refresh_experience_sources(
        experience_id,
        get_experience=experience.get_experience,
        normalize_url=_normalized_source_url,
        validate_url=web_sources._validate_public_url,
        fetch_document=web_sources._fetch_document,
    )


def list_source_checks(experience_id: int, limit: int = 30):
    experience.get_experience(experience_id)  # Validate the parent in its owning repository.
    return _source_checks.list_source_checks(experience_id, limit)


# Preserve the legacy import path while composition resides under app.host.adapters.
import sys as _sys
_sys.modules["app.experience_source_checks"] = _implementation
