"""Compatibility exports for the standalone Kaggle quota client."""
from kaggle_quota.client import KaggleQuotaClientError, fetch_quota_snapshot
__all__ = ["KaggleQuotaClientError", "fetch_quota_snapshot"]
