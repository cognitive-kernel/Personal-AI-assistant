"""Portable, SSRF-resistant public research source discovery."""
from .web_sources import SourceDocument, SourceDocumentList, SourceFetchError, SearchResultList, discover_sources, fetch_public_document, result_url_identity
from .planner import build_plan, parse_plan_response, validate_plan, validate_plan_payload
from .task_contracts import ResearchTaskValidationError, run_research_task, validate_payload
from .plan_task import ResearchPlanValidationError, run_research_plan_task
from . import repository

__all__ = [
    "SourceDocument", "SourceDocumentList", "SourceFetchError", "SearchResultList",
    "discover_sources", "fetch_public_document", "result_url_identity",
    "build_plan", "parse_plan_response", "validate_plan", "validate_plan_payload",
    "ResearchTaskValidationError", "run_research_task", "validate_payload",
    "ResearchPlanValidationError", "run_research_plan_task", "repository",
]
