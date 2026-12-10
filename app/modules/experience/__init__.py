"""Public API for the portable Experience module."""
from .source_urls import normalize_source_url
from .infrastructure.learning_client import get_retained_knowledge_item
from . import service, retrieval, task_handlers, source_checks, consent, feedback, embedding_cache, records

__all__ = [
    "normalize_source_url", "get_retained_knowledge_item", "service",
    "retrieval", "task_handlers", "source_checks", "consent", "feedback",
    "embedding_cache", "records",
]


def configure_host_ports(
    *,
    task_runtime,
    research,
    llm_runtime,
    ollama,
    sandbox_client,
    sandbox_consent,
    task_context_factory,
) -> None:
    """Configure optional in-process Host ports without exposing implementation imports."""
    from . import service, retrieval, source_checks, task_handlers
    from .api import routes
    from .infrastructure import http_clients

    http_clients.task_runtime = task_runtime
    http_clients.research = research
    http_clients.llm_runtime = llm_runtime
    service.ollama = ollama
    retrieval.ollama = ollama
    source_checks.web_sources = research
    task_handlers.web_sources = research
    task_handlers.sandbox_client = sandbox_client
    routes.task_manager = task_runtime
    routes.sandbox_consent = sandbox_consent
    routes.task_context_factory = task_context_factory


__all__.append("configure_host_ports")
