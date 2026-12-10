from __future__ import annotations
import json
import os
import re
import sqlite3
import threading
from pathlib import Path
from typing import Any
from .config import SETTING_DEFAULTS, defaults

_RUNTIME_SETTINGS_LOCK = threading.RLock()
_RUNTIME_SETTINGS_OVERRIDES: dict[str, Any] = {}


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def _connect(path: str) -> sqlite3.Connection:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=10, factory=ClosingConnection)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn

def settings_connection() -> sqlite3.Connection:
    return _connect(defaults.settings_db_path)

def _learning_module_database():
    from .modules.learning.infrastructure import database as module_database

    legacy_path = Path(defaults.learning_db_path).expanduser().resolve()
    configured = os.getenv("LEARNING_MODULE_DB_PATH")
    if configured and Path(configured).expanduser().resolve() == legacy_path:
        raise ValueError("LEARNING_MODULE_DB_PATH must be separate from the legacy Learning database.")
    module_database.configure_database_path(
        lambda: Path(defaults.learning_db_path).expanduser().resolve().with_name("learning-module.sqlite3")
    )
    return module_database


def legacy_learning_connection() -> sqlite3.Connection:
    """Open the preserved pre-module Learning database for migration only."""
    return _connect(defaults.learning_db_path)


def learning_connection() -> sqlite3.Connection:
    """Open the preserved Host-side Learning database for legacy integrations."""
    return _connect(defaults.learning_db_path)


def legacy_learning_connection() -> sqlite3.Connection:
    """Explicit alias for the pre-module Learning database used by migrations."""
    return _connect(defaults.learning_db_path)

_INTERNAL_CODEX_CONTEXT_VARIANT = re.compile(
    r"-codex-(?:ctx(?:[0-9]+)?(?:-paa-[0-9]+-[0-9]+-[a-f0-9]{12})?|64k)$",
    re.IGNORECASE,
)


def _legacy_chat_model_base(model: Any) -> Any:
    """Do not migrate an app-generated temporary Codex variant into chat settings."""
    if not isinstance(model, str):
        return model
    value = model.strip()
    match = _INTERNAL_CODEX_CONTEXT_VARIANT.search(value)
    if match is None or match.start() == 0:
        return model
    return value[:match.start()]


def init_databases() -> None:
    """Initialize versioned settings/learning stores and seed missing default settings."""
    os.environ["CLOUD_RESOURCES_DB_PATH"] = str(defaults.cloud_resources_db_path)
    module_database = _learning_module_database()
    from .schema_registry import (
        LEARNING_MIGRATIONS,
        SETTINGS_MIGRATIONS,
        initialize_database_file,
    )

    initialize_database_file(defaults.settings_db_path, SETTINGS_MIGRATIONS)
    initialize_database_file(defaults.learning_db_path, LEARNING_MIGRATIONS)

    from .modules.task_runtime.application import manager as task_runtime_manager
    task_runtime_manager.initialize_task_store()

    with settings_connection() as conn:
        existing_rows = conn.execute("SELECT key, value_json FROM settings").fetchall()
        existing_settings = {
            row["key"]: json.loads(row["value_json"]) for row in existing_rows
        }
        for key, value in SETTING_DEFAULTS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings(key, value_json) VALUES (?, ?)",
                (key, json.dumps(value)),
            )
        # Preserve a user's pre-profile model and resource choices during upgrade.
        # Explicit per-purpose environment overrides remain authoritative.
        if "ollama_model" in existing_settings:
            legacy_to_profile = {
                "ollama_num_ctx": "ollama_num_ctx",
                "ollama_num_thread": "ollama_num_thread",
                "ollama_timeout_seconds": "ollama_timeout_seconds",
            }
            for prefix in ("chat", "learning", "programming"):
                for suffix, legacy_key in legacy_to_profile.items():
                    profile_key = f"{prefix}_{suffix}"
                    if profile_key not in existing_settings and legacy_key in existing_settings:
                        conn.execute(
                            "UPDATE settings SET value_json=?, updated_at=CURRENT_TIMESTAMP WHERE key=?",
                            (json.dumps(existing_settings[legacy_key]), profile_key),
                        )

            # Seed a missing chat profile from the legacy model choice.
            if (
                "chat_ollama_model" not in existing_settings
                and os.getenv("CHAT_OLLAMA_MODEL") is None
            ):
                conn.execute(
                    "UPDATE settings SET value_json=?, updated_at=CURRENT_TIMESTAMP WHERE key=?",
                    (
                        json.dumps(_legacy_chat_model_base(existing_settings["ollama_model"])),
                        "chat_ollama_model",
                    ),
                )

            # Move only the former built-in learning default. Preserve any custom
            # model choice and honor an explicit environment override.
            learning_model_override = os.getenv("LEARNING_OLLAMA_MODEL")
            if (
                "learning_ollama_model" not in existing_settings
                and isinstance(learning_model_override, str)
                and learning_model_override.strip()
            ):
                conn.execute(
                    "UPDATE settings SET value_json=?, updated_at=CURRENT_TIMESTAMP WHERE key=?",
                    (json.dumps(learning_model_override.strip()), "learning_ollama_model"),
                )
            elif existing_settings.get("learning_ollama_model") == "qwen3:8b":
                conn.execute(
                    "UPDATE settings SET value_json=?, updated_at=CURRENT_TIMESTAMP WHERE key=?",
                    (json.dumps("gpt-oss:20b"), "learning_ollama_model"),
                )

        # A Codex context variant is a generated task-local model, never a durable
        # chat model. Normalize the persisted value regardless of whether it came
        # from a legacy setting, a profile, or an environment-seeded default.
        # Ordinary user-selected model tags are not changed.
        chat_model_row = conn.execute(
            "SELECT value_json FROM settings WHERE key=?",
            ("chat_ollama_model",),
        ).fetchone()
        if chat_model_row is not None:
            saved_chat_model = json.loads(chat_model_row["value_json"])
            base_chat_model = _legacy_chat_model_base(saved_chat_model)
            if base_chat_model != saved_chat_model:
                conn.execute(
                    "UPDATE settings SET value_json=?, updated_at=CURRENT_TIMESTAMP WHERE key=?",
                    (json.dumps(base_chat_model), "chat_ollama_model"),
                )
    module_database.ensure_initialized()
    from .modules.learning.infrastructure.legacy_candidates_migration import migrate_legacy_chat_candidates
    migrate_legacy_chat_candidates(defaults.learning_db_path)
    _sync_learning_module_settings(get_settings())

def get_settings() -> dict[str, Any]:
    with settings_connection() as conn:
        rows = conn.execute("SELECT key, value_json FROM settings ORDER BY key").fetchall()
    settings = {row["key"]: json.loads(row["value_json"]) for row in rows}
    with _RUNTIME_SETTINGS_LOCK:
        settings.update(_RUNTIME_SETTINGS_OVERRIDES)
    return settings


def _sync_learning_module_settings(settings: dict[str, Any]) -> None:
    from .modules.learning.infrastructure.settings import SUPPORTED_SETTING_KEYS
    payload = {key: settings[key] for key in SUPPORTED_SETTING_KEYS if key in settings}
    os.environ["LEARNING_SETTINGS_JSON"] = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def update_runtime_settings(values: dict[str, Any]) -> dict[str, Any]:
    """Apply validated settings until process restart without writing them to disk."""
    unknown = set(values) - set(SETTING_DEFAULTS)
    if unknown:
        raise ValueError("Unsupported settings: " + ", ".join(sorted(unknown)))
    with _RUNTIME_SETTINGS_LOCK:
        _RUNTIME_SETTINGS_OVERRIDES.update(values)
    settings = get_settings()
    _sync_learning_module_settings(settings)
    from .modules.llm_runtime import ollama as llm_runtime
    llm_runtime.configure_runtime(settings=settings)
    return settings


def update_settings(values: dict[str, Any]) -> dict[str, Any]:
    unknown = set(values) - set(SETTING_DEFAULTS)
    if unknown:
        raise ValueError("Unsupported settings: " + ", ".join(sorted(unknown)))
    with settings_connection() as conn:
        for key, value in values.items():
            conn.execute("""INSERT INTO settings(key, value_json, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json, updated_at=CURRENT_TIMESTAMP""",
                (key, json.dumps(value)))
    with _RUNTIME_SETTINGS_LOCK:
        for key in values:
            _RUNTIME_SETTINGS_OVERRIDES.pop(key, None)
    settings = get_settings()
    from .modules.llm_runtime import ollama as llm_runtime
    llm_runtime.configure_runtime(settings=settings)
    return settings
