"""Pure candidate-review policies owned by the Learning module.

These functions intentionally have no Host, database, network, or sibling-module
dependencies so the policy can be imported and tested with the module alone.
"""
from __future__ import annotations

import re
from typing import Any

_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_MULTI_LABEL_PUBLIC_SUFFIXES = frozenset({
    "co.uk", "org.uk", "gov.uk", "ac.uk", "com.au", "net.au", "org.au",
    "co.nz", "co.jp", "com.br", "com.cn", "com.sg", "com.tw", "com.hk",
    "co.in", "co.za", "com.mx", "com.tr", "co.kr", "com.my", "com.ph",
})


def registrable_source_domain(host: str) -> str:
    """Return a conservative registrable-domain approximation for diversity checks.

    This deliberately is not a full Public Suffix List implementation.
    """
    if not isinstance(host, str):
        raise TypeError("host must be a string.")
    normalized = host.casefold().rstrip(".")
    labels = normalized.split(".")
    if len(labels) <= 2:
        return normalized
    suffix2 = ".".join(labels[-2:])
    if suffix2 in _MULTI_LABEL_PUBLIC_SUFFIXES:
        return ".".join(labels[-3:])
    return suffix2


def validate_digest(value: Any, field: str) -> str:
    """Validate a lowercase SHA-256 digest and preserve its original value."""
    if not isinstance(field, str) or not field:
        raise ValueError("field must be a non-empty string.")
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError(f"{field} must be a lowercase SHA-256 digest.")
    return value
