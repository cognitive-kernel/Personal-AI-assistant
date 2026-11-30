import pytest

from app.modules.experience import normalize_source_url


def test_normalize_source_url_preserves_query_and_removes_fragment():
    assert normalize_source_url("https://example.com/path?q=1#section") == "https://example.com/path?q=1"


@pytest.mark.parametrize("url", ["http://example.com", "https://", "https://user:pass@example.com", "https://example.com:bad", "x" * 2049])
def test_normalize_source_url_rejects_unsafe_or_invalid_values(url):
    with pytest.raises(ValueError):
        normalize_source_url(url)
