"""Cloud Resources-owned checksummed schema migrations.

The migration SQL is shared with the Host's legacy migration registry only
through this module-owned definition.
"""
from __future__ import annotations

from ..infrastructure.database import Migration

MIGRATIONS = (
    Migration(
        1,
        "cloud-resource-discovery-initial",
        (
            """CREATE TABLE cloud_resource_candidates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_url TEXT NOT NULL UNIQUE,
                provider_domain TEXT NOT NULL,
                title TEXT NOT NULL,
                content_sha256 TEXT NOT NULL CHECK(length(content_sha256) = 64),
                resource_signals_json TEXT NOT NULL DEFAULT '[]',
                evidence_excerpt TEXT NOT NULL DEFAULT '',
                discovery_query TEXT NOT NULL,
                review_status TEXT NOT NULL DEFAULT 'unreviewed'
                    CHECK(review_status IN ('unreviewed','approved','rejected')),
                availability_status TEXT NOT NULL DEFAULT 'unknown'
                    CHECK(availability_status IN ('unknown','available','unavailable','requires_auth')),
                quota_json TEXT NOT NULL DEFAULT '{}',
                terms_url TEXT,
                first_seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                last_seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_cloud_candidates_domain ON cloud_resource_candidates(provider_domain, last_seen_at DESC)",
            "CREATE INDEX idx_cloud_candidates_review ON cloud_resource_candidates(review_status, last_seen_at DESC)",
            """CREATE TABLE cloud_resource_discovery_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                finished_at TEXT,
                status TEXT NOT NULL DEFAULT 'running'
                    CHECK(status IN ('running','completed','partial','failed')),
                queries_attempted INTEGER NOT NULL DEFAULT 0 CHECK(queries_attempted >= 0),
                sources_seen INTEGER NOT NULL DEFAULT 0 CHECK(sources_seen >= 0),
                candidates_upserted INTEGER NOT NULL DEFAULT 0 CHECK(candidates_upserted >= 0),
                query_results_json TEXT NOT NULL DEFAULT '[]',
                error_summary TEXT
            )""",
            "CREATE INDEX idx_cloud_discovery_runs_started ON cloud_resource_discovery_runs(started_at DESC, id DESC)",
            "CREATE INDEX idx_cloud_discovery_runs_status ON cloud_resource_discovery_runs(status, started_at DESC)",
        ),
    ),
    Migration(
        2,
        "cloud-resource-review-and-freshness",
        (
            """ALTER TABLE cloud_resource_candidates ADD COLUMN freshness_status TEXT NOT NULL
               DEFAULT 'fresh' CHECK(freshness_status IN ('fresh','stale','unknown'))""",
            "ALTER TABLE cloud_resource_candidates ADD COLUMN reviewed_at TEXT",
            """ALTER TABLE cloud_resource_candidates ADD COLUMN reviewed_content_sha256 TEXT
               CHECK(reviewed_content_sha256 IS NULL OR length(reviewed_content_sha256) = 64)""",
            """UPDATE cloud_resource_candidates
               SET review_status='unreviewed', availability_status='unknown',
                   quota_json='{}', terms_url=NULL
               WHERE review_status != 'unreviewed'""",
            "CREATE INDEX idx_cloud_candidates_freshness ON cloud_resource_candidates(freshness_status, last_seen_at DESC)",
            "CREATE INDEX idx_cloud_candidates_reviewed ON cloud_resource_candidates(reviewed_at DESC)",
        ),
    ),
    Migration(
        3,
        "cloud-resource-evidence-claims",
        (
            """CREATE TABLE cloud_resource_claims (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_id INTEGER NOT NULL REFERENCES cloud_resource_candidates(id) ON DELETE CASCADE,
                source_content_sha256 TEXT NOT NULL CHECK(length(source_content_sha256) = 64),
                claim_type TEXT NOT NULL,
                value_json TEXT NOT NULL,
                unit TEXT,
                evidence_quote TEXT NOT NULL,
                adapter_id TEXT NOT NULL,
                review_status TEXT NOT NULL DEFAULT 'unreviewed'
                    CHECK(review_status IN ('unreviewed','accepted','rejected')),
                is_current INTEGER NOT NULL DEFAULT 1 CHECK(is_current IN (0,1)),
                extracted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(candidate_id, source_content_sha256, claim_type, value_json, evidence_quote)
            )""",
            "CREATE INDEX idx_cloud_claims_current ON cloud_resource_claims(candidate_id, is_current, claim_type)",
            "CREATE INDEX idx_cloud_claims_review ON cloud_resource_claims(review_status, is_current, extracted_at DESC)",
        ),
    ),
    Migration(
        4,
        "cloud-resource-claim-review-audit",
        ("ALTER TABLE cloud_resource_claims ADD COLUMN reviewed_at TEXT",),
    ),
    Migration(
        5,
        "cloud-provider-consent-and-quota-snapshots",
        (
            """CREATE TABLE provider_access_consents (
                provider_id TEXT PRIMARY KEY CHECK(provider_id = 'kaggle'),
                enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
                user_consent INTEGER NOT NULL DEFAULT 0 CHECK(user_consent IN (0,1)),
                executable_path TEXT NOT NULL DEFAULT '',
                consent_version TEXT NOT NULL DEFAULT 'kaggle-quota-readonly-v1',
                consented_at TEXT,
                revoked_at TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK(enabled = 0 OR
                      (user_consent = 1 AND length(trim(executable_path)) > 0
                       AND consented_at IS NOT NULL))
            )""",
            """CREATE TABLE provider_access_consent_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider_id TEXT NOT NULL CHECK(provider_id = 'kaggle'),
                event_type TEXT NOT NULL CHECK(event_type IN ('consent_granted','consent_revoked')),
                consent_version TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE provider_quota_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider_id TEXT NOT NULL CHECK(provider_id = 'kaggle'),
                resource TEXT NOT NULL CHECK(resource IN ('GPU','TPU')),
                used_hours REAL NOT NULL CHECK(used_hours >= 0),
                remaining_hours REAL NOT NULL CHECK(remaining_hours >= 0),
                total_hours REAL NOT NULL CHECK(total_hours >= 0),
                observed_at TEXT NOT NULL,
                refresh_at TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_provider_consent_events_created ON provider_access_consent_events(provider_id, created_at DESC, id DESC)",
            "CREATE INDEX idx_provider_quota_latest ON provider_quota_snapshots(provider_id, resource, observed_at DESC, id DESC)",
        ),
    ),
    Migration(
        6,
        "oci-readonly-limit-consent-and-snapshots",
        (
            """CREATE TABLE oci_limit_access_consents (
                provider_id TEXT PRIMARY KEY CHECK(provider_id = 'oracle_cloud'),
                enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
                user_consent INTEGER NOT NULL DEFAULT 0 CHECK(user_consent IN (0,1)),
                executable_path TEXT NOT NULL DEFAULT '',
                config_file TEXT NOT NULL DEFAULT '',
                profile TEXT NOT NULL DEFAULT '',
                region TEXT NOT NULL DEFAULT '',
                compartment_id TEXT NOT NULL DEFAULT '',
                consent_version TEXT NOT NULL DEFAULT 'oci-readonly-limits-v1',
                consented_at TEXT,
                revoked_at TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK(enabled = 0 OR (
                    user_consent = 1 AND length(trim(executable_path)) > 0
                    AND length(trim(config_file)) > 0 AND length(trim(profile)) > 0
                    AND length(trim(region)) > 0 AND length(trim(compartment_id)) > 0
                    AND consented_at IS NOT NULL
                ))
            )""",
            """CREATE TABLE oci_limit_consent_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider_id TEXT NOT NULL CHECK(provider_id = 'oracle_cloud'),
                event_type TEXT NOT NULL CHECK(event_type IN ('consent_granted','consent_revoked')),
                consent_version TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE oci_limit_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider_id TEXT NOT NULL CHECK(provider_id = 'oracle_cloud'),
                resource_name TEXT NOT NULL,
                limit_value REAL NOT NULL CHECK(limit_value >= 0),
                used_value REAL CHECK(used_value IS NULL OR used_value >= 0),
                available_value REAL CHECK(available_value IS NULL OR available_value >= 0),
                scope_type TEXT NOT NULL DEFAULT '',
                scope_value TEXT NOT NULL DEFAULT '',
                region TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(provider_id, resource_name, scope_type, scope_value, observed_at)
            )""",
            "CREATE INDEX idx_oci_limit_consent_events_created ON oci_limit_consent_events(created_at DESC, id DESC)",
            "CREATE INDEX idx_oci_limit_snapshots_latest ON oci_limit_snapshots(provider_id, resource_name, observed_at DESC, id DESC)",
        ),
    ),
    Migration(
        7,
        "cloud-resource-selection-plan-history",
        (
            """CREATE TABLE cloud_resource_selection_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_version TEXT NOT NULL,
                requirements_json TEXT NOT NULL,
                limitations_json TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL CHECK(status IN ('candidate_found','no_eligible_candidate')),
                selected_candidate_id INTEGER,
                execution_authorized INTEGER NOT NULL DEFAULT 0 CHECK(execution_authorized = 0),
                remote_execution_enabled INTEGER NOT NULL DEFAULT 0 CHECK(remote_execution_enabled = 0),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_cloud_selection_plans_created ON cloud_resource_selection_plans(created_at DESC, id DESC)",
            """CREATE TABLE cloud_resource_selection_decisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_id INTEGER NOT NULL REFERENCES cloud_resource_selection_plans(id) ON DELETE CASCADE,
                candidate_id INTEGER,
                provider_domain TEXT,
                content_sha256 TEXT CHECK(content_sha256 IS NULL OR length(content_sha256) = 64),
                eligible_for_adapter_review INTEGER NOT NULL CHECK(eligible_for_adapter_review IN (0,1)),
                preflight_status TEXT NOT NULL CHECK(preflight_status IN ('blocked','needs_review','ready_for_provider_adapter')),
                capabilities_json TEXT NOT NULL DEFAULT '{}',
                reasons_json TEXT NOT NULL DEFAULT '[]',
                policy_blockers_json TEXT NOT NULL DEFAULT '[]',
                policy_review_needed_json TEXT NOT NULL DEFAULT '[]',
                evaluated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_cloud_selection_decisions_plan ON cloud_resource_selection_decisions(plan_id, eligible_for_adapter_review, id)",
            "CREATE INDEX idx_cloud_selection_decisions_candidate ON cloud_resource_selection_decisions(candidate_id, evaluated_at DESC)",
        ),
    ),
    Migration(
        8,
        "cloud-discovery-task-lease-reconciliation",
        (
            "ALTER TABLE cloud_resource_discovery_runs ADD COLUMN task_id INTEGER",
            "ALTER TABLE cloud_resource_discovery_runs ADD COLUMN task_worker_id TEXT",
            "ALTER TABLE cloud_resource_discovery_runs ADD COLUMN task_lease_epoch INTEGER",
            "CREATE INDEX idx_cloud_discovery_runs_task ON cloud_resource_discovery_runs(task_id, status)",
        ),
    ),
    Migration(
        9,
        "move-kaggle-consent-and-quota-to-cloud-quota",
        (
            "DROP TABLE provider_quota_snapshots",
            "DROP TABLE provider_access_consent_events",
            "DROP TABLE provider_access_consents",
        ),
    ),
    Migration(
        10,
        "move-oci-consent-and-limits-to-cloud-quota",
        (
            "DROP TABLE oci_limit_snapshots",
            "DROP TABLE oci_limit_consent_events",
            "DROP TABLE oci_limit_access_consents",
        ),
    ),


)
