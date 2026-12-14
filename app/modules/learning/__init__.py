"""Portable deterministic learning rubric and retained-knowledge APIs."""
from . import retained_knowledge
from .rubric import RUBRIC_VERSION, normalize_concept_text, score_with_rubric, validate_rubric
from .domain.prerequisite_graph import prerequisite_ancestors, validate_prerequisite_update
from .infrastructure.settings import get_settings

__all__ = ["RUBRIC_VERSION", "normalize_concept_text", "score_with_rubric", "validate_rubric", "retained_knowledge", "prerequisite_ancestors", "validate_prerequisite_update", "get_settings"]
__all__ += ["configure_host_storage", "initialize_storage", "learning_connection", "database_path", "migrate_legacy_chat_candidates", "sync_settings", "configure_candidate_lifecycle_ports"]


def configure_host_storage(legacy_path):
    """Configure Learning's private database beside the preserved legacy store."""
    import os
    from pathlib import Path
    from .infrastructure import database

    legacy = Path(legacy_path).expanduser().resolve()
    configured = os.getenv("LEARNING_MODULE_DB_PATH")
    if configured and Path(configured).expanduser().resolve() == legacy:
        raise ValueError("LEARNING_MODULE_DB_PATH must be separate from the legacy Learning database.")
    database.configure_database_path(
        lambda: legacy.with_name("learning-module.sqlite3")
    )


def initialize_storage() -> None:
    from .infrastructure import database
    database.ensure_initialized()


def learning_connection():
    from .infrastructure import database
    database.ensure_initialized()
    return database.connect()


def database_path():
    from .infrastructure import database
    return database.database_path()


def migrate_legacy_chat_candidates(source_path):
    from .infrastructure.legacy_candidates_migration import migrate_legacy_chat_candidates
    return migrate_legacy_chat_candidates(source_path)


def sync_settings(settings):
    import json
    import os
    from .infrastructure.settings import SUPPORTED_SETTING_KEYS

    payload = {key: settings[key] for key in SUPPORTED_SETTING_KEYS if key in settings}
    os.environ["LEARNING_SETTINGS_JSON"] = json.dumps(
        payload, ensure_ascii=False, separators=(",", ":")
    )


def configure_candidate_lifecycle_ports(*, db, web_sources, usage_metrics, ollama) -> None:
    from .application import candidate_lifecycle
    candidate_lifecycle.configure_ports(
        db=db,
        web_sources=web_sources,
        usage_metrics=usage_metrics,
        ollama=ollama,
    )

