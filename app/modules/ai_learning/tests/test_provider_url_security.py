"""Security regression coverage for provider URL classification."""
import pytest

from ai_learning.browser_automation import _is_provider_login_url, _is_provider_request


@pytest.mark.parametrize("url", [
    "https://auth.openai.com/",
    "https://chatgpt.com/auth/login",
    "https://chatgpt.com/log-in",
    "https://chat.openai.com/auth/login",
])
def test_real_provider_login_urls(url):
    assert _is_provider_login_url(url)


@pytest.mark.parametrize("url", [
    "https://auth.openai.com.evil.example/login",
    "https://auth.openai.com@evil.example/login",
    "https://evil.example/?next=https://auth.openai.com/login",
    "https://evil.example/auth.openai.com",
    "https://chatgpt.com/c/example?next=/login",
    "https://chatgpt.com/c/login-explanation",
    "http://auth.openai.com/login",
    "https://auth.openai.com:444/login",
    "https://[malformed",
])
def test_untrusted_or_unrelated_url_is_not_a_provider_login(url):
    assert not _is_provider_login_url(url)


def test_provider_request_uses_hostname_boundary():
    assert _is_provider_request("https://api.openai.com/v1")
    assert _is_provider_request("https://chatgpt.com/")
    assert not _is_provider_request("https://openai.com.evil.example/")
    assert not _is_provider_request("https://evil.example/?host=chatgpt.com")
    assert not _is_provider_request("https://chatgpt.com@evil.example/")
