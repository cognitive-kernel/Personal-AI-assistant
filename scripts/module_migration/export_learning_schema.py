"""Export the final Learning-owned SQLite schema from the legacy registry for review.

This is a one-way development-time inspection tool. It never opens or changes a
project database; all legacy migrations run against an in-memory SQLite database.
"""
from __future__ import annotations

import argparse
import json
import re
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
    from app.host.schema_registry import LEARNING_MIGRATIONS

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
        unexpected = sorted(existing - owned_tables - {
            "task_queue", "task_events", "knowledge_items", "temporary_knowledge_candidates",
            "knowledge_candidate_reviews", "chat_feedback", "factual_knowledge",
            "factual_evidence", "factual_tests", "knowledge_relations", "factual_review_cache",
            "factual_claim_revisions", "factual_knowledge_review_events",
            "factual_knowledge_manual_reviews", "factual_source_checks",
            "knowledge_review_evidence", "knowledge_peer_consultations",
            "knowledge_review_attempts", "factual_oracle_reviews",
        })
        if missing:
            raise RuntimeError(f"Learning-owned tables missing from the final registry: {missing}")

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

        return {
            "contract_version": 1,
            "source": "app.host.schema_registry.LEARNING_MIGRATIONS",
            "tables": [table for table in tables if table["name"] in LEARNING_TABLES],
            "candidate_review_tables": [table for table in tables if table["name"] in CANDIDATE_REVIEW_TABLES],
            "table_count": len(LEARNING_TABLES),
            "candidate_review_table_count": len(CANDIDATE_REVIEW_TABLES),
            "missing_tables": missing,
            "unexpected_final_tables": unexpected,
            "external_foreign_key_count": sum(
                len(table["external_foreign_keys"]) for table in tables
            ),
        }
    finally:
        connection.close()


def write_module_migrations(payload: dict) -> None:
    """Append the 27 remaining Learning-owned tables as module migration v3."""
    existing_tables = {"assessment_semantic_reviews", "learning_chat_candidates"}
    statements: list[str] = []
    for table in payload["tables"]:
        if table["name"] in existing_tables:
            continue
        sql = table["create_sql"]
        external_tables = {fk["table"] for fk in table["external_foreign_keys"]}
        for external_table in external_tables:
            foreign_keys = [
                fk for fk in table["external_foreign_keys"]
                if fk["table"] == external_table
            ]
            pattern = re.compile(
                rf"\s+REFERENCES\s+{re.escape(external_table)}"
                r"\s*\(\s*[A-Za-z_][A-Za-z0-9_]*\s*\)"
                r"(?:\s+ON\s+(?:DELETE|UPDATE)\s+\w+)*",
                re.IGNORECASE,
            )
            sql, removed = pattern.subn("", sql)
            if removed != len(foreign_keys):
                raise RuntimeError(
                    f"Could not detach all external foreign keys from {table['name']}."
                )
        if re.search(r"\bREFERENCES\s+(?:temporary_knowledge_candidates|knowledge_items)\b", sql, re.I):
            raise RuntimeError(f"External module reference remains in {table['name']}.")
        statements.append(re.sub(r"\s+", " ", sql).strip())
        statements.extend(
            re.sub(r"\s+", " ", index["sql"]).strip()
            for index in table["indexes"]
        )

    migration_lines = [
        "    # BEGIN GENERATED LEARNING SCHEMA",
        "    Migration(",
        "        3,",
        '        "learning-owned-schema-v1",',
        "        (",
    ]
    migration_lines.extend("            " + repr(statement) + "," for statement in statements)
    migration_lines.extend([
        "        ),",
        "    ),",
        "    # END GENERATED LEARNING SCHEMA",
    ])
    migration_lines.extend([
        "    Migration(",
        "        4,",
        '        "candidate-review-evidence-v1",',
        "        (",
    ])
    owned_tables = set(LEARNING_TABLES) | set(CANDIDATE_REVIEW_TABLES)
    review_statements: list[str] = []
    for table in payload["candidate_review_tables"]:
        sql = table["create_sql"]
        external_tables = {fk["table"] for fk in table["external_foreign_keys"]}
        for external_table in external_tables:
            foreign_keys = [fk for fk in table["external_foreign_keys"] if fk["table"] == external_table]
            pattern = re.compile(
                rf"\\s+REFERENCES\\s+{re.escape(external_table)}"
                r"\\s*\\(\\s*[A-Za-z_][A-Za-z0-9_]*\\s*\\)"
                r"(?:\\s+ON\\s+(?:DELETE|UPDATE)\\s+\\w+)*", re.IGNORECASE,
            )
            sql, removed = pattern.subn("", sql)
            if removed != len(foreign_keys):
                raise RuntimeError(f"Could not detach external foreign keys from {table['name']}.")
        if re.search(r"\\bREFERENCES\\s+(?!"+ "|".join(re.escape(n) for n in sorted(owned_tables)) +r")", sql, re.I):
            raise RuntimeError(f"External module reference remains in {table['name']}.")
        review_statements.append(re.sub(r"\\s+", " ", sql).strip())
        review_statements.extend(
            re.sub(r"\\s+", " ", index["sql"]).strip() for index in table["indexes"]
        )
    migration_lines.extend("            " + repr(statement) + "," for statement in review_statements)
    migration_lines.extend([
        "        ),",
        "    ),",
        "    # END GENERATED LEARNING SCHEMA",
    ])
    migration_block = "\\n".join(migration_lines)
    target = ROOT / "app" / "modules" / "learning" / "infrastructure" / "migrations.py"
    source = target.read_text(encoding="utf-8")
    marker = re.compile(
        r"    # BEGIN GENERATED LEARNING SCHEMA\n[\s\S]*?"
        r"    # END GENERATED LEARNING SCHEMA\n"
    )
    if marker.search(source):
        source = marker.sub(migration_block + "\n", source)
    else:
        needle = "\n)\n\n\ndef initialize_learning_store"
        if needle not in source:
            raise RuntimeError("Learning migration insertion point was not found.")
        source = source.replace(needle, "\n" + migration_block + needle, 1)
    target.write_text(source, encoding="utf-8")

    manifest_path = ROOT / "app" / "modules" / "learning" / "module.toml"
    manifest = manifest_path.read_text(encoding="utf-8")
    if "schema_version = 2" in manifest:
        manifest = manifest.replace("schema_version = 2", "schema_version = 3", 1)
    if "schema_version = 3" in manifest:
        manifest = manifest.replace("schema_version = 3", "schema_version = 4", 1)
    elif "schema_version = 4" not in manifest:
        raise RuntimeError("Unexpected Learning module schema version.")
    manifest_path.write_text(manifest, encoding="utf-8")

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--write-module", action="store_true")
    args = parser.parse_args()
    payload = export_schema()
    if args.write_module:
        write_module_migrations(payload)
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
