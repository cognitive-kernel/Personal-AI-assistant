"""Versioned schema owned exclusively by the Task Runtime module."""
from __future__ import annotations

from ..database import Migration

TASK_RUNTIME_MIGRATIONS = (
    Migration(
        1,
        "durable-task-queue-and-events",
        (
            """CREATE TABLE task_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_type TEXT NOT NULL CHECK(length(trim(task_type)) > 0),
                payload_json TEXT NOT NULL,
                priority INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'queued'
                    CHECK(status IN ('queued','running','pause_requested','paused',
                                     'cancel_requested','cancelled','succeeded','failed')),
                attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts >= 0),
                max_attempts INTEGER NOT NULL DEFAULT 1 CHECK(max_attempts >= 1),
                checkpoint_json TEXT,
                result_json TEXT,
                error TEXT,
                scheduled_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                lease_owner TEXT,
                lease_expires_at TEXT,
                lease_epoch INTEGER NOT NULL DEFAULT 0 CHECK(lease_epoch >= 0),
                dedupe_key TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_task_runtime_ready ON task_queue(status, scheduled_at, priority DESC, id)",
            "CREATE INDEX idx_task_runtime_lease ON task_queue(status, lease_expires_at)",
            "CREATE INDEX idx_task_runtime_owner_epoch ON task_queue(lease_owner, lease_epoch)",
            "CREATE UNIQUE INDEX idx_task_runtime_dedupe_key ON task_queue(dedupe_key) WHERE dedupe_key IS NOT NULL",
            """CREATE TABLE task_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL REFERENCES task_queue(id) ON DELETE CASCADE,
                event_type TEXT NOT NULL CHECK(event_type IN ('created','status_changed','priority_changed','scheduled')),
                old_status TEXT,
                new_status TEXT NOT NULL,
                old_priority INTEGER,
                new_priority INTEGER NOT NULL,
                old_scheduled_at TEXT,
                new_scheduled_at TEXT NOT NULL,
                occurred_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_task_runtime_events_task_id_id ON task_events(task_id, id DESC)",
            """CREATE TRIGGER task_runtime_events_after_insert
               AFTER INSERT ON task_queue
               BEGIN
                 INSERT INTO task_events(
                   task_id, event_type, old_status, new_status,
                   old_priority, new_priority, old_scheduled_at, new_scheduled_at
                 ) VALUES (
                   NEW.id, 'created', NULL, NEW.status,
                   NULL, NEW.priority, NULL, NEW.scheduled_at
                 );
               END""",
            """CREATE TRIGGER task_runtime_events_after_update
               AFTER UPDATE ON task_queue
               WHEN OLD.status IS NOT NEW.status
                 OR OLD.priority IS NOT NEW.priority
                 OR OLD.scheduled_at IS NOT NEW.scheduled_at
               BEGIN
                 INSERT INTO task_events(
                   task_id, event_type, old_status, new_status,
                   old_priority, new_priority, old_scheduled_at, new_scheduled_at
                 ) VALUES (
                   NEW.id,
                   CASE
                     WHEN OLD.status IS NOT NEW.status THEN 'status_changed'
                     WHEN OLD.priority IS NOT NEW.priority THEN 'priority_changed'
                     ELSE 'scheduled'
                   END,
                   OLD.status, NEW.status, OLD.priority, NEW.priority,
                   OLD.scheduled_at, NEW.scheduled_at
                 );
               END""",
        ),
    ),
)


def initialize_store() -> None:
    """Create or verify the Task Runtime schema in its private database."""
    from ..database import initialize_store as initialize_database

    initialize_database(TASK_RUNTIME_MIGRATIONS)
