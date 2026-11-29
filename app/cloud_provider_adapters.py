"""Compatibility exports; implementation is owned by cloud_resource_evidence."""
from cloud_resource_evidence.adapters import (
    CloudProviderAdapter, ExtractedResourceClaim, GenericPublicPageAdapter,
    KaggleCliDocsAdapter, OracleCloudAlwaysFreeDocsAdapter, extract_resource_claims,
)

__all__ = [
    "CloudProviderAdapter", "ExtractedResourceClaim", "GenericPublicPageAdapter",
    "KaggleCliDocsAdapter", "OracleCloudAlwaysFreeDocsAdapter", "extract_resource_claims",
]
