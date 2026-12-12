from engineering_module.api.security import is_loopback_client_host


def test_loopback_ipv4_client_is_allowed():
    assert is_loopback_client_host("127.0.0.1") is True


def test_loopback_ipv6_client_is_allowed():
    assert is_loopback_client_host("::1") is True


def test_non_loopback_client_is_rejected():
    assert is_loopback_client_host("192.0.2.10") is False


def test_missing_or_invalid_client_is_rejected():
    assert is_loopback_client_host(None) is False
    assert is_loopback_client_host("localhost") is False
