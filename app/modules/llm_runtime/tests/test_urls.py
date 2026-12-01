import pytest

from llm_runtime.urls import (
    ProviderURLValidationError,
    normalize_loopback_base_url,
    normalize_openai_base_url,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("http://localhost:11434", "http://127.0.0.1:11434"),
        ("http://127.0.0.1:11434/", "http://127.0.0.1:11434"),
        ("https://[::1]:11434", "https://[::1]:11434"),
    ],
)
def test_loopback_url_normalization(value, expected):
    assert normalize_loopback_base_url(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "https://example.com",
        "http://192.168.1.10:11434",
        "http://user:pass@127.0.0.1:11434",
        "http://127.0.0.1:11434/api",
        "http://127.0.0.1:",
        "http://[fe80::1%25eth0]:11434",
        "not-a-url",
    ],
)
def test_loopback_url_rejects_non_local_or_ambiguous_urls(value):
    with pytest.raises(ProviderURLValidationError):
        normalize_loopback_base_url(value)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("https://api.example.com/v1", "https://api.example.com/v1"),
        ("http://localhost:1234/v1", "http://127.0.0.1:1234/v1"),
        ("http://[::1]:1234/v1", "http://[::1]:1234/v1"),
    ],
)
def test_openai_url_normalization(value, expected):
    assert normalize_openai_base_url(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "http://api.example.com/v1",
        "https://user:pass@example.com/v1",
        "https://example.com/v1/../admin",
        "https://example.com/v1?redirect=1",
        "https://example.com:",
        "",
    ],
)
def test_openai_url_rejects_unsafe_urls(value):
    with pytest.raises(ProviderURLValidationError):
        normalize_openai_base_url(value)
