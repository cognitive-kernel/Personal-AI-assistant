"""Validation and normalization for persisted HTTPS source references."""
from __future__ import annotations

from urllib.parse import urlparse, urlunparse


def normalize_source_url(url: str) -> str:
    if not isinstance(url, str) or len(url) > 2048:
        raise ValueError("Saved source URL is invalid.")
    parsed = urlparse(url)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        raise ValueError("Only saved HTTPS source URLs can be revalidated.")
    if parsed.username or parsed.password:
        raise ValueError("Saved source URLs containing credentials are blocked.")
    try:
        parsed.port
    except ValueError as exc:
        raise ValueError("Saved source URL has an invalid port.") from exc
    return urlunparse(parsed._replace(fragment=""))

