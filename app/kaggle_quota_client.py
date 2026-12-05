"""Backward-compatible host import; implementation lives in the portable cloud_quota module."""
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from app.modules.cloud_quota import kaggle_quota_client as _implementation
from app.modules.cloud_quota.kaggle_quota_client import KaggleQuotaClientError, fetch_quota_snapshot

_ALLOWED_ENVIRONMENT = _implementation._ALLOWED_ENVIRONMENT
_credential_environment = _implementation._credential_environment
