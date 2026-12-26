"""GitHub App authentication for Autonomous Engineering dispatch.

Private keys stay on the host. Installation tokens are cached only in memory
and refreshed before expiry; neither JWTs nor installation tokens are persisted.
"""
from __future__ import annotations

import base64
import json
import os
import threading
import time
from pathlib import Path
from typing import Any

import httpx
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.serialization import load_pem_private_key


_API_VERSION = "2022-11-28"
_TOKEN_REFRESH_SKEW_SECONDS = 300
_TOKEN_TIMEOUT_SECONDS = 20
_CACHE_LOCK = threading.Lock()
_CACHED_TOKEN: str | None = None
_CACHED_EXPIRY = 0.0


class GitHubAppAuthError(RuntimeError):
    """Raised when configured GitHub App credentials cannot mint a token."""


def _b64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _create_app_jwt(app_id: str, private_key_pem: bytes, *, now: int | None = None) -> str:
    issued_at = int(time.time()) if now is None else int(now)
    header = _b64url(json.dumps({"alg": "RS256", "typ": "JWT"}, separators=(",", ":")).encode())
    claims = _b64url(
        json.dumps(
            {"iat": issued_at - 60, "exp": issued_at + 540, "iss": app_id},
            separators=(",", ":"),
        ).encode()
    )
    unsigned = f"{header}.{claims}"
    try:
        private_key = load_pem_private_key(private_key_pem, password=None)
        signature = private_key.sign(
            unsigned.encode("ascii"), padding.PKCS1v15(), hashes.SHA256()
        )
    except (TypeError, ValueError) as exc:
        raise GitHubAppAuthError("GitHub App private key is invalid or unreadable.") from exc
    return f"{unsigned}.{_b64url(signature)}"


def _configured_app_credentials() -> tuple[str, str, Path] | None:
    app_id = os.getenv("AUTONOMOUS_ENGINEERING_GITHUB_APP_ID", "").strip()
    installation_id = os.getenv(
        "AUTONOMOUS_ENGINEERING_GITHUB_INSTALLATION_ID", ""
    ).strip()
    private_key_file = os.getenv(
        "AUTONOMOUS_ENGINEERING_GITHUB_APP_PRIVATE_KEY_FILE", ""
    ).strip()
    configured = (bool(app_id), bool(installation_id), bool(private_key_file))
    if not any(configured):
        return None
    if not all(configured):
        raise GitHubAppAuthError(
            "GitHub App authentication requires App ID, Installation ID, and private-key file."
        )
    if not app_id.isdigit() or not installation_id.isdigit():
        raise GitHubAppAuthError("GitHub App IDs must contain digits only.")
    return app_id, installation_id, Path(private_key_file).expanduser()


def _mint_installation_token(app_id: str, installation_id: str, key_path: Path) -> tuple[str, float]:
    try:
        key_pem = key_path.read_bytes()
    except OSError as exc:
        raise GitHubAppAuthError("GitHub App private-key file cannot be read.") from exc

    jwt = _create_app_jwt(app_id, key_pem)
    endpoint = (
        "https://api.github.com/app/installations/"
        f"{installation_id}/access_tokens"
    )
    try:
        response = httpx.post(
            endpoint,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {jwt}",
                "X-GitHub-Api-Version": _API_VERSION,
                "User-Agent": "Personal-AI-Assistant-Autonomous-Engineering",
            },
            timeout=_TOKEN_TIMEOUT_SECONDS,
        )
    except httpx.HTTPError as exc:
        raise GitHubAppAuthError("Could not contact GitHub to obtain an installation token.") from exc

    if response.status_code != 201:
        raise GitHubAppAuthError(
            f"GitHub rejected GitHub App authentication (HTTP {response.status_code})."
        )
    try:
        payload: dict[str, Any] = response.json()
        token = payload["token"]
        expires_at = payload["expires_at"]
        from datetime import datetime

        expiry = datetime.fromisoformat(expires_at.replace("Z", "+00:00")).timestamp()
    except (KeyError, TypeError, ValueError) as exc:
        raise GitHubAppAuthError("GitHub returned an invalid installation-token response.") from exc
    if not isinstance(token, str) or not token:
        raise GitHubAppAuthError("GitHub returned an empty installation token.")
    return token, expiry


def get_installation_token() -> str | None:
    """Return a configured App installation token, or None if App auth is unset.

    Explicit short-lived token configuration remains supported for compatibility.
    """
    global _CACHED_TOKEN, _CACHED_EXPIRY

    token = os.getenv("AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN", "").strip()
    if token:
        return token
    token_file = os.getenv("AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN_FILE", "").strip()
    if token_file:
        try:
            token = Path(token_file).expanduser().read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise GitHubAppAuthError("Configured GitHub installation-token file cannot be read.") from exc
        if not token:
            raise GitHubAppAuthError("Configured GitHub installation-token file is empty.")
        return token

    credentials = _configured_app_credentials()
    if credentials is None:
        return None

    with _CACHE_LOCK:
        if _CACHED_TOKEN and time.time() < _CACHED_EXPIRY - _TOKEN_REFRESH_SKEW_SECONDS:
            return _CACHED_TOKEN
        token, expiry = _mint_installation_token(*credentials)
        _CACHED_TOKEN = token
        _CACHED_EXPIRY = expiry
        return token


def _reset_token_cache_for_tests() -> None:
    global _CACHED_TOKEN, _CACHED_EXPIRY
    with _CACHE_LOCK:
        _CACHED_TOKEN = None
        _CACHED_EXPIRY = 0.0
