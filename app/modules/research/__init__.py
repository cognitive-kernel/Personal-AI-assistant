"""Portable, SSRF-resistant public research source discovery."""
from .web_sources import SourceDocument, SourceDocumentList, SourceFetchError, SearchResultList, discover_sources, fetch_public_document, result_url_identity

__all__ = ["SourceDocument", "SourceDocumentList", "SourceFetchError", "SearchResultList", "discover_sources", "fetch_public_document", "result_url_identity"]
