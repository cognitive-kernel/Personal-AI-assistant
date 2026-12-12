"""Export and verify the Learning-owned SQLite schema from its private migrations.

This read-only inspection tool never opens or changes a project database.
All module migrations run against an in-memory SQLite database.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LEARNING_TABLES = (
    "assessment_attempts",
    "assessment_semantic_reviews",
    "browser_learning_courses",
    "browser_learning_lessons",
    "browser_learning_worker_lease",
    "curriculum_update_proposals",
    "learning_candidate_channel_runs",
    "learning_chat_candidates",
    "learning_escalations",
    "learning_evidence",
    "learning_global_budget_reservations",
    "learning_global_daily_budgets",
    "learning_jobs",
    "learning_knowledge_graph_edges",
    "learning_path_coverage",
    "learning_path_research",
    "learning_path_topics",
    "learning_paths",
    "learning_pipeline_budget_reservations",
    "learning_pipeline_budgets",
    "learning_release_watch",
    "learning_research_source_text",
    "learning_review_events",
    "learning_review_schedule",
    "learning_source_snapshots",
    "learning_source_sync_events",
    "learning_source_text",
    "learning_topic_prerequisites",
    "lesson_reviews",
)

CANDIDATE_REVIEW_TABLES = (
    "knowledge_items",
    "temporary_knowledge_candidates",
    "knowledge_review_evidence",
    "knowledge_peer_consultations",
    "knowledge_review_attempts",
    "knowledge_candidate_reviews",
)


def export_schema() -> dict:
    from app.modules.learning.infrastructure.migrations import LEARNING_MIGRATIONS

    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        for migration in LEARNING_MIGRATIONS:
            for statement in migration.statements:
                connection.execute(statement)

        existing = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        owned_tables = set(LEARNING_TABLES) | set(CANDIDATE_REVIEW_TABLES)
        missing = sorted(owned_tables - existing)
        unexpected = sorted(existing - owned_tables)
        if missing:
            raise RuntimeError(f"Learning-owned tables missing from the private migrations: {missing}")
        if unexpected:
            raise RuntimeError(f"Unexpected tables in the Learning private database: {unexpected}")

        tables = []
        for name in (*LEARNING_TABLES, *CANDIDATE_REVIEW_TABLES):
            row = connection.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
                (name,),
            ).fetchone()
            if row is None or not row[0]:
                raise RuntimeError(f"Learning table has no canonical CREATE TABLE statement: {name}")
            indexes = [
                {"name": index[0], "sql": index[1]}
                for index in connection.execute(
                    "SELECT name,sql FROM sqlite_master WHERE type='index' AND tbl_name=? AND sql IS NOT NULL ORDER BY name",
                    (name,),
                )
            ]
            foreign_keys = [
                {
                    "table": fk[2],
                    "from": fk[3],
                    "to": fk[4],
                    "on_update": fk[5],
                    "on_delete": fk[6],
                }
                for fk in connection.execute(f"PRAGMA foreign_key_list({name})")
            ]
            tables.append({
                "name": name,
                "create_sql": row[0],
                "indexes": indexes,
                "foreign_keys": foreign_keys,
                "external_foreign_keys": [
                    fk for fk in foreign_keys if fk["table"] not in owned_tables
                ],
            })

        external_foreign_key_count = sum(
            len(table["external_foreign_keys"]) for table in tables
        )
        if external_foreign_key_count:
            raise RuntimeError(
                f"Learning schema contains {external_foreign_key_count} foreign keys outside its module."
            )

        return {
            "contract_version": 1,
            "source": "app.modules.learning.infrastructure.migrations.LEARNING_MIGRATIONS",
            "tables": [table for table in tables if table["name"] in LEARNING_TABLES],
            "candidate_review_tables": [table for table in tables if table["name"] in CANDIDATE_REVIEW_TABLES],
            "table_count": len(LEARNING_TABLES),
            "candidate_review_table_count": len(CANDIDATE_REVIEW_TABLES),
            "missing_tables": missing,
            "unexpected_final_tables": unexpected,
            "external_foreign_key_count": external_foreign_key_count,
        }
    finally:
        connection.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    payload = export_schema()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Exported {payload['table_count']} Learning-owned tables; "
        f"{payload['external_foreign_key_count']} foreign keys cross module ownership."
    )
    if payload["table_count"] != 29 or payload["candidate_review_table_count"] != 6:
        raise SystemExit("Expected 29 core Learning tables and 6 candidate-review tables.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
