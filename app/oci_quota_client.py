"""Compatibility exports for the standalone OCI quota client."""
from oci_quota.client import OciQuotaClientError, fetch_service_limits
__all__ = ["OciQuotaClientError", "fetch_service_limits"]
