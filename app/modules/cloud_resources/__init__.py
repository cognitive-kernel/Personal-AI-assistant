"""Portable cloud resource extraction, policy and planning primitives."""
from .cloud_provider_adapters import ExtractedResourceClaim, GenericPublicPageAdapter, KaggleCliDocsAdapter, OracleCloudAlwaysFreeDocsAdapter, extract_resource_claims
from .domain.cloud_resource_policy import assess_candidate
from .cloud_resource_planner import ResourcePlanningError, build_selection_plan
from .candidate_extraction import (CandidateExtractionError, candidate_record, normalize_source_url, resource_signals, is_recognized_provider_domain, candidate_source_classification, candidate_source_rank)
from .errors import CloudResourceError, CloudResourceNotFoundError, CloudResourceConflictError
from .schema import MIGRATIONS
from . import repository
from .service import CloudResourcesService

__all__ = ["ExtractedResourceClaim", "GenericPublicPageAdapter", "KaggleCliDocsAdapter", "OracleCloudAlwaysFreeDocsAdapter", "extract_resource_claims", "assess_candidate", "ResourcePlanningError", "build_selection_plan", "CandidateExtractionError", "candidate_record", "normalize_source_url", "resource_signals", "is_recognized_provider_domain", "candidate_source_classification", "candidate_source_rank", "CloudResourceError", "CloudResourceNotFoundError", "CloudResourceConflictError", "repository", "CloudResourcesService", "MIGRATIONS"]

# Public module-owned discovery API; optional peers are reached through versioned HTTP clients.
from . import discovery
__all__.append("discovery")

def database_path():
    """Return the private Cloud Resources database path through the module API."""
    from .infrastructure import database
    return database.database_path()


__all__.append("database_path")
