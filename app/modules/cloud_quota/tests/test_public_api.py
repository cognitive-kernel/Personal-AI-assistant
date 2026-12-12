from app.modules.cloud_quota import (
    KaggleQuotaClientError,
    OciQuotaClientError,
    fetch_quota_snapshot,
    fetch_service_limits,
    parse_quota_csv,
    parse_limits_json,
)


def test_cloud_quota_legacy_facade_contracts_are_publicly_exported():
    assert callable(fetch_quota_snapshot)
    assert callable(fetch_service_limits)
    assert callable(parse_quota_csv)
    assert callable(parse_limits_json)
    assert issubclass(KaggleQuotaClientError, Exception)
    assert issubclass(OciQuotaClientError, Exception)
