"""Validate provider-neutral Codex settings without exposing credentials."""
from __future__ import annotations

import os
import re
from urllib.parse import urlsplit


def resolve_provider_environment(environ: dict[str, str] | None = None) -> dict[str, object]:
    values = os.environ if environ is None else environ
    provider = values.get("AUTONOMOUS_ENGINEERING_PROVIDER", "ollama-local").strip().casefold()
    if not re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", provider):
        raise ValueError("AUTONOMOUS_ENGINEERING_PROVIDER must be a valid provider identifier.")

    is_ollama = provider == "ollama-local"
    local_proxy = values.get("AUTONOMOUS_ENGINEERING_PROVIDER_LOCAL_PROXY", "").strip().casefold() == "true"
    default_url = "http://127.0.0.1:11434/v1/" if is_ollama else ""
    base_url = values.get("AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL", default_url).strip()
    if not base_url:
        raise ValueError("AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL is required for non-local providers.")
    parsed = urlsplit(base_url)
    loopback_hosts = {"127.0.0.1", "localhost", "::1"}
    if local_proxy:
        if parsed.scheme != "http" or parsed.hostname not in loopback_hosts:
            raise ValueError("The credential-isolating provider proxy must use an HTTP loopback endpoint.")
    elif parsed.scheme not in ({"http", "https"} if is_ollama else {"https"}):
        raise ValueError("Remote providers must use HTTPS; HTTP is allowed only for loopback adapters.")
    if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Provider base URL must be absolute and contain no credentials, query, or fragment.")
    if is_ollama and parsed.hostname not in loopback_hosts:
        raise ValueError("Ollama is restricted to a loopback endpoint.")

    wire_api = values.get("AUTONOMOUS_ENGINEERING_PROVIDER_WIRE_API", "responses").strip().casefold()
    if wire_api not in {"responses", "chat"}:
        raise ValueError("AUTONOMOUS_ENGINEERING_PROVIDER_WIRE_API must be 'responses' or 'chat'.")
    requires_auth = not (is_ollama or local_proxy)
    key_env = values.get("AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY_ENV", "OPENAI_API_KEY").strip()
    if requires_auth and not re.fullmatch(r"[A-Z_][A-Z0-9_]{0,63}", key_env):
        raise ValueError("AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY_ENV must be an environment variable name.")

    return {
        "provider": provider,
        "base_url": base_url.rstrip("/") + "/",
        "wire_api": wire_api,
        "requires_auth": requires_auth,
        "api_key_env": key_env if requires_auth else None,
    }
