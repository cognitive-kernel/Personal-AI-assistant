"""Backward-compatible host import; implementation lives in the portable cloud_quota module."""
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from app.modules.cloud_quota import oci_quota_client as _implementation
from app.modules.cloud_quota.oci_quota_client import OciQuotaClientError, fetch_service_limits

_ALLOWED_ENVIRONMENT = _implementation._ALLOWED_ENVIRONMENT
_REGION = _implementation._REGION
_PROFILE = _implementation._PROFILE
_OCID = _implementation._OCID
_environment = _implementation._environment
