from __future__ import annotations

import base64
import json
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from engineering_module.infrastructure import github_app_auth


@pytest.fixture(autouse=True)
def reset_token_cache():
    github_app_auth._reset_token_cache_for_tests()
    yield
    github_app_auth._reset_token_cache_for_tests()


def _private_key_file(tmp_path):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    path = tmp_path / "github-app.pem"
    path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )
    return key, path


def test_app_jwt_has_github_claims_and_valid_signature(tmp_path):
    private_key, path = _private_key_file(tmp_path)
    now = int(time.time())

    jwt = github_app_auth._create_app_jwt("6400142", path.read_bytes(), now=now)
    header_part, claims_part, signature_part = jwt.split(".")
    decode = lambda value: base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    header = json.loads(decode(header_part))
    claims = json.loads(decode(claims_part))

    assert header == {"alg": "RS256", "typ": "JWT"}
    assert claims == {"iat": now - 60, "exp": now + 540, "iss": "6400142"}
    private_key.public_key().verify(
        decode(signature_part),
        f"{header_part}.{claims_part}".encode("ascii"),
        padding.PKCS1v15(),
        hashes.SHA256(),
    )


def test_installation_token_is_minted_and_cached(monkeypatch, tmp_path):
    _, key_path = _private_key_file(tmp_path)
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_GITHUB_APP_ID", "6400142")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_GITHUB_INSTALLATION_ID", "197579670")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_GITHUB_APP_PRIVATE_KEY_FILE", str(key_path))
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN", raising=False)
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN_FILE", raising=False)

    calls = []

    class Response:
        status_code = 201

        @staticmethod
        def json():
            return {
                "token": "installation-token",
                "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            }

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return Response()

    monkeypatch.setattr(httpx, "post", fake_post)

    assert github_app_auth.get_installation_token() == "installation-token"
    assert github_app_auth.get_installation_token() == "installation-token"
    assert len(calls) == 1
    assert calls[0][0].endswith("/app/installations/197579670/access_tokens")
    assert calls[0][1]["headers"]["Authorization"].startswith("Bearer ")


def test_partial_app_configuration_fails_closed(monkeypatch):
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_GITHUB_APP_ID", "6400142")
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_GITHUB_INSTALLATION_ID", raising=False)
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_GITHUB_APP_PRIVATE_KEY_FILE", raising=False)

    with pytest.raises(github_app_auth.GitHubAppAuthError):
        github_app_auth.get_installation_token()


def test_no_token_or_app_configuration_returns_none(monkeypatch):
    for name in (
        "AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN",
        "AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN_FILE",
        "AUTONOMOUS_ENGINEERING_GITHUB_APP_ID",
        "AUTONOMOUS_ENGINEERING_GITHUB_INSTALLATION_ID",
        "AUTONOMOUS_ENGINEERING_GITHUB_APP_PRIVATE_KEY_FILE",
    ):
        monkeypatch.delenv(name, raising=False)

    assert github_app_auth.get_installation_token() is None
