"""Portable, side-effect-free URL policies for local and OpenAI-compatible LLM providers."""
from __future__ import annotations

import ipaddress
import urllib.parse


class ProviderURLValidationError(ValueError):
    """Raised when a provider endpoint violates the module's URL security policy."""


def normalize_loopback_base_url(value: str) -> str:
    """Validate an Ollama HTTP(S) base URL and restrict it to a loopback IP literal."""
    if not isinstance(value, str):
        raise ProviderURLValidationError("Ollama URL must be a string.")
    base = value.rstrip("/")
    try:
        parsed = urllib.parse.urlparse(base)
        hostname = parsed.hostname
    except ValueError as exc:
        raise ProviderURLValidationError("Ollama URL must be a valid HTTP(S) URL.") from exc
    if parsed.scheme not in {"http", "https"} or not hostname:
        raise ProviderURLValidationError("Ollama URL must be a valid HTTP(S) URL.")
    if parsed.username is not None or parsed.password is not None:
        raise ProviderURLValidationError("Credentials in the Ollama URL are not supported.")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ProviderURLValidationError("Ollama URL contains an invalid port.") from exc
    if parsed.netloc.endswith(":"):
        raise ProviderURLValidationError("Ollama URL contains an invalid empty port.")
    if parsed.path or parsed.query or parsed.fragment or "?" in base or "#" in base:
        raise ProviderURLValidationError("Ollama URL must be a base URL without a path, query, or fragment.")
    if port is not None and not 1 <= port <= 65535:
        raise ProviderURLValidationError("Ollama URL contains an invalid port.")
    if "%" in hostname:
        raise ProviderURLValidationError("Scoped IPv6 addresses are not supported for Ollama.")
    if hostname.lower() == "localhost":
        netloc = "127.0.0.1" if port is None else f"127.0.0.1:{port}"
        parsed = parsed._replace(netloc=netloc)
        base = urllib.parse.urlunparse(parsed)
        hostname = "127.0.0.1"
    try:
        address = ipaddress.ip_address(hostname)
        loopback = address.is_loopback
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
            loopback = False
    except ValueError:
        loopback = False
    if not loopback:
        raise ProviderURLValidationError("Only a loopback IP literal or exact localhost endpoint is allowed.")
    return base


def normalize_openai_base_url(value: str) -> str:
    """Validate an OpenAI-compatible URL; plaintext HTTP is restricted to loopback."""
    if not isinstance(value, str) or not value.strip() or len(value) > 2048:
        raise ProviderURLValidationError("OpenAI-compatible base URL must be a non-empty URL of at most 2048 characters.")
    raw = value.strip().rstrip("/")
    try:
        parsed = urllib.parse.urlparse(raw)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise ProviderURLValidationError("OpenAI-compatible base URL is malformed.") from exc
    if (
        parsed.scheme not in {"https", "http"} or not hostname
        or parsed.username is not None or parsed.password is not None
        or parsed.query or parsed.fragment or "?" in raw or "#" in raw
        or parsed.netloc.endswith(":") or (port is not None and not 1 <= port <= 65535)
        or len(parsed.path) > 512
        or any(part in {".", ".."} for part in parsed.path.split("/"))
    ):
        raise ProviderURLValidationError("OpenAI-compatible base URL is invalid.")
    if parsed.scheme != "https":
        try:
            is_loopback = ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            is_loopback = hostname.lower() == "localhost"
        if not is_loopback:
            raise ProviderURLValidationError("Non-local OpenAI-compatible endpoints must use HTTPS.")
    if hostname.lower() == "localhost":
        netloc = "127.0.0.1" if port is None else f"127.0.0.1:{port}"
        parsed = parsed._replace(netloc=netloc)
        raw = urllib.parse.urlunparse(parsed)
    return raw
