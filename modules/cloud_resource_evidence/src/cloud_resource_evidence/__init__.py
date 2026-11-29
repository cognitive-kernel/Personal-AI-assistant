"""Standalone cloud-resource evidence extraction and conservative review policy."""
from .adapters import (
    CloudProviderAdapter, ExtractedResourceClaim, GenericPublicPageAdapter,
    KaggleCliDocsAdapter, OracleCloudAlwaysFreeDocsAdapter, extract_resource_claims,
)
from .policy import assess_candidate

__all__ = [
    "CloudProviderAdapter", "ExtractedResourceClaim", "GenericPublicPageAdapter",
    "KaggleCliDocsAdapter", "OracleCloudAlwaysFreeDocsAdapter",
    "extract_resource_claims", "assess_candidate",
]
