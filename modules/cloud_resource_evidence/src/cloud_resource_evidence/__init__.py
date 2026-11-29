"""Standalone cloud-resource evidence extraction and conservative review policy."""
from .adapters import (
    CloudProviderAdapter, ExtractedResourceClaim, GenericPublicPageAdapter,
    KaggleCliDocsAdapter, OracleCloudAlwaysFreeDocsAdapter, extract_resource_claims,
)
from .policy import assess_candidate
from .planner import ResourcePlanningError, build_selection_plan

__all__ = [
    "CloudProviderAdapter", "ExtractedResourceClaim", "GenericPublicPageAdapter",
    "KaggleCliDocsAdapter", "OracleCloudAlwaysFreeDocsAdapter",
    "extract_resource_claims", "assess_candidate", "ResourcePlanningError", "build_selection_plan",
]
