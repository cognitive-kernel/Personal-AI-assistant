"""Knowledge-owned schema registry for all Knowledge persistence.

Migration 1 is the original source-index schema and is kept byte-for-byte
compatible with its recorded checksum. New Knowledge repositories append here.
"""
from __future__ import annotations

from . import database

MIGRATIONS = (
    database.Migration(1, "knowledge-source-index", (
        """CREATE TABLE knowledge_sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            license_note TEXT NOT NULL DEFAULT 'Reuse terms not independently reviewed; retain source attribution.',
            status TEXT NOT NULL DEFAULT 'indexed',
            fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE knowledge_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id INTEGER NOT NULL REFERENCES knowledge_sources(id) ON DELETE CASCADE,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            embedding_json TEXT,
            embedding_model TEXT,
            UNIQUE(source_id, chunk_index)
        )""",
        "CREATE VIRTUAL TABLE knowledge_chunks_fts USING fts5(content)",
        "CREATE INDEX idx_knowledge_chunks_source ON knowledge_chunks(source_id, chunk_index)",
    )),
    database.Migration(2, "knowledge-factual-source-revalidation-history", (
        """CREATE TABLE knowledge_source_revalidation_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            knowledge_id INTEGER NOT NULL CHECK(knowledge_id > 0),
            source_ref TEXT NOT NULL CHECK(length(trim(source_ref)) BETWEEN 1 AND 2048),
            outcome TEXT NOT NULL CHECK(outcome IN ('baseline','unchanged','changed','excerpt_missing','unavailable','blocked')),
            previous_content_sha256 TEXT CHECK(previous_content_sha256 IS NULL OR length(previous_content_sha256) = 64),
            current_content_sha256 TEXT CHECK(current_content_sha256 IS NULL OR length(current_content_sha256) = 64),
            evidence_excerpt_sha256 TEXT CHECK(evidence_excerpt_sha256 IS NULL OR length(evidence_excerpt_sha256) = 64),
            error_kind TEXT NOT NULL DEFAULT '',
            checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX idx_knowledge_source_revalidation_claim ON knowledge_source_revalidation_history(knowledge_id, checked_at DESC, id DESC)",
        "CREATE INDEX idx_knowledge_source_revalidation_source ON knowledge_source_revalidation_history(source_ref, checked_at DESC, id DESC)",
    )),
    database.Migration(3, "knowledge-factual-claim-domain", (
        "CREATE TABLE factual_knowledge (\n id INTEGER PRIMARY KEY AUTOINCREMENT,\n domain TEXT NOT NULL DEFAULT 'python' CHECK(domain = 'python'),\n claim TEXT NOT NULL CHECK(length(trim(claim)) > 0),\n normalized_claim TEXT NOT NULL CHECK(length(trim(normalized_claim)) > 0),\n claim_hash TEXT NOT NULL,\n scope_json TEXT NOT NULL DEFAULT '{}',\n environment_name TEXT NOT NULL DEFAULT 'python',\n environment_version TEXT NOT NULL,\n evidence_level TEXT NOT NULL DEFAULT 'L0_raw' CHECK(evidence_level IN ('L0_raw','L1_sourced','L2_tested','L3_human_verified')),\n lifecycle_status TEXT NOT NULL DEFAULT 'unverified' CHECK(lifecycle_status IN ('unverified','active','conflicting','failed','superseded','needs_review')),\n risk_level TEXT NOT NULL DEFAULT 'low' CHECK(risk_level IN ('low','medium','high','critical')),\n human_verified_by TEXT,\n human_verified_at TEXT,\n verified_at TEXT,\n reverify_after TEXT,\n created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,\n updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,\n domain_name TEXT NOT NULL DEFAULT 'python' CHECK(length(trim(domain_name)) BETWEEN 1 AND 64 AND domain_name = lower(domain_name)),\n UNIQUE(claim_hash, environment_name, environment_version),\n CHECK((evidence_level = 'L3_human_verified') = (human_verified_at IS NOT NULL AND human_verified_by IS NOT NULL))\n)",
        "CREATE TABLE factual_evidence (\n id INTEGER PRIMARY KEY AUTOINCREMENT,\n knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE CASCADE,\n source_type TEXT NOT NULL CHECK(source_type IN ('official_docs','source_code','test_output','human_review','other')),\n source_ref TEXT NOT NULL CHECK(length(trim(source_ref)) > 0),\n excerpt TEXT NOT NULL DEFAULT '',\n source_hash TEXT NOT NULL,\n captured_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,\n applicability_json TEXT NOT NULL DEFAULT '{}',\n UNIQUE(knowledge_id, source_ref, source_hash)\n)",
        "CREATE TABLE factual_tests (\n id INTEGER PRIMARY KEY AUTOINCREMENT,\n knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE CASCADE,\n test_kind TEXT NOT NULL CHECK(test_kind IN ('unit','integration','reproduction','manual')),\n test_name TEXT NOT NULL,\n environment_name TEXT NOT NULL,\n environment_version TEXT NOT NULL,\n outcome TEXT NOT NULL CHECK(outcome IN ('passed','claim_failed','environment_failure','flaky','inconclusive','not_run')),\n command_hash TEXT,\n result_summary TEXT NOT NULL DEFAULT '',\n log_hash TEXT,\n executed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP\n)",
        "CREATE TABLE knowledge_relations (\n id INTEGER PRIMARY KEY AUTOINCREMENT,\n knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE CASCADE,\n related_knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE RESTRICT,\n relation_type TEXT NOT NULL CHECK(relation_type IN ('supersedes','contradicts','depends_on')),\n created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,\n CHECK(knowledge_id <> related_knowledge_id),\n UNIQUE(knowledge_id, related_knowledge_id, relation_type)\n)",
        "CREATE TABLE factual_review_cache (\n cache_key TEXT PRIMARY KEY, claim_hash TEXT NOT NULL, source_hash TEXT NOT NULL,\n model_version TEXT NOT NULL, prompt_version TEXT NOT NULL, scope_hash TEXT NOT NULL,\n result_json TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, expires_at TEXT NOT NULL\n)",
        "CREATE TABLE factual_claim_revisions (\n id INTEGER PRIMARY KEY AUTOINCREMENT,\n knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE RESTRICT,\n revision_number INTEGER NOT NULL CHECK(revision_number >= 1),\n claim TEXT NOT NULL CHECK(length(trim(claim)) > 0),\n normalized_claim TEXT NOT NULL CHECK(length(trim(normalized_claim)) > 0),\n claim_hash TEXT NOT NULL, scope_json TEXT NOT NULL DEFAULT '{}',\n environment_name TEXT NOT NULL DEFAULT 'python', environment_version TEXT NOT NULL,\n recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,\n domain_name TEXT NOT NULL DEFAULT 'python' CHECK(length(trim(domain_name)) BETWEEN 1 AND 64 AND domain_name = lower(domain_name)),\n UNIQUE(knowledge_id, revision_number)\n)",
        "CREATE TABLE factual_knowledge_review_events (\n id INTEGER PRIMARY KEY AUTOINCREMENT,\n knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE RESTRICT,\n event_type TEXT NOT NULL CHECK(event_type = 'reverification_due'),\n status_before TEXT NOT NULL CHECK(status_before = 'active'),\n status_after TEXT NOT NULL CHECK(status_after = 'needs_review'),\n due_at TEXT NOT NULL, source_hashes_json TEXT NOT NULL DEFAULT '[]',\n reason TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP\n)",
        "CREATE TABLE factual_knowledge_manual_reviews (\n id INTEGER PRIMARY KEY AUTOINCREMENT,\n knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE RESTRICT,\n reviewer TEXT NOT NULL CHECK(reviewer = 'local_user'),\n action TEXT NOT NULL CHECK(action IN ('source_approved','source_rejected')),\n evidence_level_before TEXT NOT NULL, evidence_level_after TEXT NOT NULL,\n lifecycle_before TEXT NOT NULL, lifecycle_after TEXT NOT NULL,\n source_hashes_json TEXT NOT NULL DEFAULT '[]',\n review_note TEXT NOT NULL CHECK(length(trim(review_note)) >= 20),\n created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP\n)",
        "CREATE TABLE factual_source_checks (\n id INTEGER PRIMARY KEY AUTOINCREMENT,\n knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE RESTRICT,\n evidence_id INTEGER NOT NULL REFERENCES factual_evidence(id) ON DELETE RESTRICT,\n claim_hash TEXT NOT NULL, source_ref TEXT NOT NULL, expected_source_hash TEXT NOT NULL,\n observed_content_hash TEXT,\n outcome TEXT NOT NULL CHECK(outcome IN ('unchanged','changed','unavailable','inconclusive')),\n note TEXT NOT NULL DEFAULT '', checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP\n)",
        "CREATE TABLE factual_oracle_reviews (\n id INTEGER PRIMARY KEY AUTOINCREMENT,\n knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE RESTRICT,\n claim_hash TEXT NOT NULL CHECK(length(claim_hash) = 64),\n test_source_hash TEXT NOT NULL CHECK(length(test_source_hash) = 64),\n oracle_source_url TEXT NOT NULL CHECK(substr(oracle_source_url, 1, 8) = 'https://'),\n oracle_source_hash TEXT NOT NULL CHECK(length(oracle_source_hash) = 64),\n reviewer TEXT NOT NULL CHECK(reviewer = 'local_user'),\n review_note TEXT NOT NULL CHECK(length(trim(review_note)) >= 20),\n created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP\n)",
        "CREATE INDEX idx_factual_review_cache_expiry ON factual_review_cache(expires_at)",
        "CREATE INDEX idx_factual_knowledge_status_domain ON factual_knowledge(lifecycle_status, domain)",
        "CREATE INDEX idx_factual_knowledge_domain_environment ON factual_knowledge(domain_name, environment_name, environment_version, lifecycle_status, evidence_level)",
        "CREATE INDEX idx_factual_evidence_knowledge ON factual_evidence(knowledge_id, id)",
        "CREATE INDEX idx_factual_tests_knowledge_outcome ON factual_tests(knowledge_id, outcome)",
        "CREATE INDEX idx_factual_claim_revisions_history ON factual_claim_revisions(knowledge_id, revision_number DESC)",
        "CREATE INDEX idx_factual_review_events_claim_created ON factual_knowledge_review_events(knowledge_id, created_at DESC, id DESC)",
        "CREATE INDEX idx_factual_review_events_created ON factual_knowledge_review_events(created_at DESC, id DESC)",
        "CREATE INDEX idx_factual_manual_reviews_claim_created ON factual_knowledge_manual_reviews(knowledge_id, created_at DESC, id DESC)",
        "CREATE INDEX idx_factual_source_checks_claim_checked ON factual_source_checks(knowledge_id, checked_at DESC, id DESC)",
        "CREATE INDEX idx_factual_source_checks_outcome_checked ON factual_source_checks(outcome, checked_at DESC)",
        "CREATE INDEX idx_factual_oracle_reviews_claim_created ON factual_oracle_reviews(knowledge_id, created_at DESC, id DESC)",
        "CREATE INDEX idx_factual_oracle_reviews_test_hash ON factual_oracle_reviews(test_source_hash, claim_hash)",
        "CREATE TRIGGER factual_knowledge_transition_guard BEFORE UPDATE OF lifecycle_status ON factual_knowledge\n WHEN NOT (OLD.lifecycle_status=NEW.lifecycle_status OR\n (OLD.lifecycle_status='unverified' AND NEW.lifecycle_status IN ('active','needs_review','failed')) OR\n (OLD.lifecycle_status='active' AND NEW.lifecycle_status IN ('conflicting','failed','superseded','needs_review')) OR\n (OLD.lifecycle_status='needs_review' AND NEW.lifecycle_status IN ('active','conflicting','failed','superseded')) OR\n (OLD.lifecycle_status='conflicting' AND NEW.lifecycle_status IN ('active','failed','superseded','needs_review')) OR\n (OLD.lifecycle_status='failed' AND NEW.lifecycle_status IN ('needs_review','superseded')) OR\n (OLD.lifecycle_status='superseded' AND NEW.lifecycle_status='needs_review'))\n BEGIN SELECT RAISE(ABORT,'invalid factual knowledge lifecycle transition'); END",
        "CREATE TRIGGER factual_knowledge_level_guard BEFORE UPDATE OF evidence_level ON factual_knowledge\n WHEN NOT (OLD.evidence_level=NEW.evidence_level OR\n (OLD.evidence_level='L0_raw' AND NEW.evidence_level='L1_sourced') OR\n (OLD.evidence_level='L1_sourced' AND NEW.evidence_level='L2_tested') OR\n (OLD.evidence_level='L2_tested' AND NEW.evidence_level='L3_human_verified'))\n BEGIN SELECT RAISE(ABORT,'invalid factual knowledge evidence-level transition'); END",
        "CREATE TRIGGER factual_knowledge_source_required BEFORE UPDATE OF evidence_level ON factual_knowledge\n WHEN NEW.evidence_level IN ('L1_sourced','L2_tested','L3_human_verified')\n AND NOT EXISTS(SELECT 1 FROM factual_evidence WHERE knowledge_id=NEW.id)\n BEGIN SELECT RAISE(ABORT,'evidence level requires traceable evidence'); END",
        "CREATE TRIGGER factual_knowledge_test_required BEFORE UPDATE OF evidence_level ON factual_knowledge\n WHEN NEW.evidence_level IN ('L2_tested','L3_human_verified')\n AND NOT EXISTS(SELECT 1 FROM factual_tests WHERE knowledge_id=NEW.id AND outcome='passed'\n AND environment_name=NEW.environment_name AND environment_version=NEW.environment_version)\n BEGIN SELECT RAISE(ABORT,'tested evidence level requires a passing applicable test'); END",
        "CREATE TRIGGER factual_knowledge_active_guard BEFORE UPDATE OF lifecycle_status ON factual_knowledge\n WHEN NEW.lifecycle_status='active' AND NEW.evidence_level='L0_raw'\n BEGIN SELECT RAISE(ABORT,'raw knowledge cannot become active'); END",
        "CREATE TRIGGER factual_knowledge_high_risk_guard BEFORE UPDATE OF lifecycle_status ON factual_knowledge\n WHEN NEW.lifecycle_status='active' AND NEW.risk_level IN ('high','critical')\n AND NEW.evidence_level<>'L3_human_verified'\n BEGIN SELECT RAISE(ABORT,'high-risk knowledge requires human verification'); END",
        "CREATE TRIGGER factual_knowledge_relation_supersedes_guard BEFORE INSERT ON knowledge_relations\n WHEN NEW.relation_type='supersedes' AND NOT EXISTS(\n SELECT 1 FROM factual_knowledge WHERE id=NEW.knowledge_id AND evidence_level<>'L0_raw'\n AND lifecycle_status IN ('active','needs_review'))\n BEGIN SELECT RAISE(ABORT,'only reviewed knowledge may supersede another claim'); END",
        "CREATE TRIGGER factual_claim_revision_insert AFTER INSERT ON factual_knowledge\n BEGIN INSERT INTO factual_claim_revisions(knowledge_id,revision_number,claim,normalized_claim,claim_hash,scope_json,environment_name,environment_version,domain_name)\n VALUES(NEW.id,1,NEW.claim,NEW.normalized_claim,NEW.claim_hash,NEW.scope_json,NEW.environment_name,NEW.environment_version,NEW.domain_name); END",
        "CREATE TRIGGER factual_claim_revision_update AFTER UPDATE OF claim,normalized_claim,claim_hash,scope_json,environment_name,environment_version,domain_name ON factual_knowledge\n WHEN OLD.claim IS NOT NEW.claim OR OLD.normalized_claim IS NOT NEW.normalized_claim OR OLD.claim_hash IS NOT NEW.claim_hash\n OR OLD.scope_json IS NOT NEW.scope_json OR OLD.environment_name IS NOT NEW.environment_name\n OR OLD.environment_version IS NOT NEW.environment_version OR OLD.domain_name IS NOT NEW.domain_name\n BEGIN INSERT INTO factual_claim_revisions(knowledge_id,revision_number,claim,normalized_claim,claim_hash,scope_json,environment_name,environment_version,domain_name)\n SELECT NEW.id,COALESCE(MAX(revision_number),0)+1,NEW.claim,NEW.normalized_claim,NEW.claim_hash,NEW.scope_json,NEW.environment_name,NEW.environment_version,NEW.domain_name\n FROM factual_claim_revisions WHERE knowledge_id=NEW.id; END",
        "CREATE TRIGGER factual_claim_revision_immutable BEFORE UPDATE ON factual_claim_revisions\n BEGIN SELECT RAISE(ABORT,'factual claim revisions are immutable'); END",
        "CREATE TRIGGER factual_claim_revision_delete_immutable BEFORE DELETE ON factual_claim_revisions\n BEGIN SELECT RAISE(ABORT,'factual claim revisions are immutable'); END",
    )),
)


def initialize_store() -> None:
    database.initialize_store(MIGRATIONS)
