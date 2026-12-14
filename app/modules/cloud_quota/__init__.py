"""Portable, host-independent cloud account quota readers."""

from .kaggle_quota import KaggleQuotaError, KaggleQuotaSnapshot, ResourceQuota, parse_quota_csv
from .kaggle_quota_client import KaggleQuotaClientError, fetch_quota_snapshot
from .oci_quota import OciQuotaError, OciQuotaSnapshot, OciServiceLimit, parse_limits_json
from .oci_quota_client import OciQuotaClientError, fetch_service_limits


from .provider_store import (
    CloudQuotaStoreError,
    KAGGLE_PROVIDER_ID,
    KAGGLE_QUOTA_CONSENT_VERSION,
    OCI_PROVIDER_ID,
    OCI_LIMIT_CONSENT_VERSION,
    get_provider_consent,
    record_provider_consent,
    list_provider_consent_events,
    save_provider_quota_snapshot,
    list_provider_quota_snapshots,
    get_oci_limit_consent,
    record_oci_limit_consent,
    list_oci_limit_consent_events,
    save_oci_limit_snapshot,
    list_oci_limit_snapshots,
    import_legacy_cloud_resources,
)

__all__ = [
    "KaggleQuotaError", "KaggleQuotaSnapshot", "ResourceQuota", "parse_quota_csv",
    "KaggleQuotaClientError", "fetch_quota_snapshot",
    "OciQuotaError", "OciQuotaSnapshot", "OciServiceLimit", "parse_limits_json",
    "OciQuotaClientError", "fetch_service_limits",
    "CloudQuotaStoreError", "KAGGLE_PROVIDER_ID", "KAGGLE_QUOTA_CONSENT_VERSION",
    "OCI_PROVIDER_ID", "OCI_LIMIT_CONSENT_VERSION", "get_provider_consent",
    "record_provider_consent", "list_provider_consent_events", "save_provider_quota_snapshot",
    "list_provider_quota_snapshots", "get_oci_limit_consent", "record_oci_limit_consent",
    "list_oci_limit_consent_events", "save_oci_limit_snapshot", "list_oci_limit_snapshots", "import_legacy_cloud_resources",
]
