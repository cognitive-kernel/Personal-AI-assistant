"""Pinned-IP urllib transports with hostname-preserving TLS verification.

The caller must supply a resolver that validates URL policy and every DNS answer.
This package provides transport pinning; it is not a URL/SSRF policy engine.
"""
from .transport import PinnedHTTPHandler, PinnedHTTPSHandler

__all__ = ["PinnedHTTPHandler", "PinnedHTTPSHandler"]
