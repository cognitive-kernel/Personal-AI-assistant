"""Compatibility exports for the standalone oci_quota package."""
from oci_quota import OciQuotaError, OciQuotaSnapshot, OciServiceLimit, parse_limits_json
__all__ = ["OciQuotaError", "OciQuotaSnapshot", "OciServiceLimit", "parse_limits_json"]
