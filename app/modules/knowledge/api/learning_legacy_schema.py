"""knowledge module-owned legacy schema migrations for the former shared Learning database.

The Host composes these versioned statements during backward-compatible legacy
database upgrades. Runtime module code uses its own private database and does
not import the shared legacy schema.
"""
LEGACY_MIGRATIONS = (
(
        16,
        "factual-knowledge-core",
        (
            """CREATE TABLE factual_knowledge (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                domain TEXT NOT NULL DEFAULT 'python' CHECK(domain = 'python'),
                claim TEXT NOT NULL CHECK(length(trim(claim)) > 0),
                normalized_claim TEXT NOT NULL CHECK(length(trim(normalized_claim)) > 0),
                claim_hash TEXT NOT NULL,
                scope_json TEXT NOT NULL DEFAULT '{}',
                environment_name TEXT NOT NULL DEFAULT 'python',
                environment_version TEXT NOT NULL,
                evidence_level TEXT NOT NULL DEFAULT 'L0_raw'
                    CHECK(evidence_level IN ('L0_raw','L1_sourced','L2_tested','L3_human_verified')),
                lifecycle_status TEXT NOT NULL DEFAULT 'unverified'
                    CHECK(lifecycle_status IN ('unverified','active','conflicting','failed','superseded','needs_review')),
                risk_level TEXT NOT NULL DEFAULT 'low'
                    CHECK(risk_level IN ('low','medium','high','critical')),
                human_verified_by TEXT,
                human_verified_at TEXT,
                verified_at TEXT,
                reverify_after TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(claim_hash, environment_name, environment_version),
                CHECK((evidence_level = 'L3_human_verified') = (human_verified_at IS NOT NULL AND human_verified_by IS NOT NULL))
            )""",
            """CREATE TABLE factual_evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE CASCADE,
                source_type TEXT NOT NULL CHECK(source_type IN ('official_docs','source_code','test_output','human_review','other')),
                source_ref TEXT NOT NULL CHECK(length(trim(source_ref)) > 0),
                excerpt TEXT NOT NULL DEFAULT '',
                source_hash TEXT NOT NULL,
                captured_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                applicability_json TEXT NOT NULL DEFAULT '{}',
                UNIQUE(knowledge_id, source_ref, source_hash)
            )""",
            """CREATE TABLE factual_tests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE CASCADE,
                test_kind TEXT NOT NULL CHECK(test_kind IN ('unit','integration','reproduction','manual')),
                test_name TEXT NOT NULL,
                environment_name TEXT NOT NULL,
                environment_version TEXT NOT NULL,
                outcome TEXT NOT NULL CHECK(outcome IN ('passed','claim_failed','environment_failure','flaky','inconclusive','not_run')),
                command_hash TEXT,
                result_summary TEXT NOT NULL DEFAULT '',
                log_hash TEXT,
                executed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE knowledge_relations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE CASCADE,
                related_knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE RESTRICT,
                relation_type TEXT NOT NULL CHECK(relation_type IN ('supersedes','contradicts','depends_on')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK(knowledge_id <> related_knowledge_id),
                UNIQUE(knowledge_id, related_knowledge_id, relation_type)
            )""",
            """CREATE TABLE factual_review_cache (
                cache_key TEXT PRIMARY KEY,
                claim_hash TEXT NOT NULL,
                source_hash TEXT NOT NULL,
                model_version TEXT NOT NULL,
                prompt_version TEXT NOT NULL,
                scope_hash TEXT NOT NULL,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                expires_at TEXT NOT NULL
            )""",
            "CREATE INDEX idx_factual_review_cache_expiry ON factual_review_cache(expires_at)",
            "CREATE INDEX idx_factual_knowledge_status_domain ON factual_knowledge(lifecycle_status, domain)",
            "CREATE INDEX idx_factual_evidence_knowledge ON factual_evidence(knowledge_id, id)",
            "CREATE INDEX idx_factual_tests_knowledge_outcome ON factual_tests(knowledge_id, outcome)",
            """CREATE TRIGGER factual_knowledge_transition_guard
               BEFORE UPDATE OF lifecycle_status ON factual_knowledge
               WHEN NOT (
                 OLD.lifecycle_status = NEW.lifecycle_status OR
                 (OLD.lifecycle_status = 'unverified' AND NEW.lifecycle_status IN ('active','needs_review','failed')) OR
                 (OLD.lifecycle_status = 'active' AND NEW.lifecycle_status IN ('conflicting','failed','superseded','needs_review')) OR
                 (OLD.lifecycle_status = 'needs_review' AND NEW.lifecycle_status IN ('active','conflicting','failed','superseded')) OR
                 (OLD.lifecycle_status = 'conflicting' AND NEW.lifecycle_status IN ('active','failed','superseded','needs_review')) OR
                 (OLD.lifecycle_status = 'failed' AND NEW.lifecycle_status IN ('needs_review','superseded')) OR
                 (OLD.lifecycle_status = 'superseded' AND NEW.lifecycle_status = 'needs_review')
               )
               BEGIN SELECT RAISE(ABORT, 'invalid factual knowledge lifecycle transition'); END""",
            """CREATE TRIGGER factual_knowledge_level_guard
               BEFORE UPDATE OF evidence_level ON factual_knowledge
               WHEN NOT (
                 OLD.evidence_level = NEW.evidence_level OR
                 (OLD.evidence_level = 'L0_raw' AND NEW.evidence_level = 'L1_sourced') OR
                 (OLD.evidence_level = 'L1_sourced' AND NEW.evidence_level = 'L2_tested') OR
                 (OLD.evidence_level = 'L2_tested' AND NEW.evidence_level = 'L3_human_verified')
               )
               BEGIN SELECT RAISE(ABORT, 'invalid factual knowledge evidence-level transition'); END""",
            """CREATE TRIGGER factual_knowledge_source_required
               BEFORE UPDATE OF evidence_level ON factual_knowledge
               WHEN NEW.evidence_level IN ('L1_sourced','L2_tested','L3_human_verified')
                 AND NOT EXISTS (SELECT 1 FROM factual_evidence WHERE knowledge_id = NEW.id)
               BEGIN SELECT RAISE(ABORT, 'evidence level requires traceable evidence'); END""",
            """CREATE TRIGGER factual_knowledge_test_required
               BEFORE UPDATE OF evidence_level ON factual_knowledge
               WHEN NEW.evidence_level IN ('L2_tested','L3_human_verified')
                 AND NOT EXISTS (
                   SELECT 1 FROM factual_tests
                   WHERE knowledge_id = NEW.id AND outcome = 'passed'
                     AND environment_name = NEW.environment_name
                     AND environment_version = NEW.environment_version
                 )
               BEGIN SELECT RAISE(ABORT, 'tested evidence level requires a passing applicable test'); END""",
            """CREATE TRIGGER factual_knowledge_active_guard
               BEFORE UPDATE OF lifecycle_status ON factual_knowledge
               WHEN NEW.lifecycle_status = 'active' AND NEW.evidence_level = 'L0_raw'
               BEGIN SELECT RAISE(ABORT, 'raw knowledge cannot become active'); END""",
            """CREATE TRIGGER factual_knowledge_high_risk_guard
               BEFORE UPDATE OF lifecycle_status ON factual_knowledge
               WHEN NEW.lifecycle_status = 'active'
                 AND NEW.risk_level IN ('high','critical')
                 AND NEW.evidence_level <> 'L3_human_verified'
               BEGIN SELECT RAISE(ABORT, 'high-risk knowledge requires human verification'); END""",
            """CREATE TRIGGER factual_knowledge_relation_supersedes_guard
               BEFORE INSERT ON knowledge_relations
               WHEN NEW.relation_type = 'supersedes'
                 AND NOT EXISTS (
                   SELECT 1 FROM factual_knowledge
                   WHERE id = NEW.knowledge_id AND evidence_level <> 'L0_raw'
                     AND lifecycle_status IN ('active','needs_review')
                 )
               BEGIN SELECT RAISE(ABORT, 'only reviewed knowledge may supersede another claim'); END""",
        ),
    ),
(
        17,
        "factual-claim-revision-history",
        (
            """CREATE TABLE factual_claim_revisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE RESTRICT,
                revision_number INTEGER NOT NULL CHECK(revision_number >= 1),
                claim TEXT NOT NULL CHECK(length(trim(claim)) > 0),
                normalized_claim TEXT NOT NULL CHECK(length(trim(normalized_claim)) > 0),
                claim_hash TEXT NOT NULL,
                scope_json TEXT NOT NULL DEFAULT '{}',
                environment_name TEXT NOT NULL DEFAULT 'python',
                environment_version TEXT NOT NULL,
                recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(knowledge_id, revision_number)
            )""",
            """INSERT INTO factual_claim_revisions(
                   knowledge_id, revision_number, claim, normalized_claim, claim_hash,
                   scope_json, environment_name, environment_version, recorded_at
               )
               SELECT id, 1, claim, normalized_claim, claim_hash, scope_json,
                      environment_name, environment_version, created_at
               FROM factual_knowledge""",
            "CREATE INDEX idx_factual_claim_revisions_history ON factual_claim_revisions(knowledge_id, revision_number DESC)",
            """CREATE TRIGGER factual_claim_revision_insert
               AFTER INSERT ON factual_knowledge
               BEGIN
                 INSERT INTO factual_claim_revisions(
                   knowledge_id, revision_number, claim, normalized_claim, claim_hash,
                   scope_json, environment_name, environment_version
                 ) VALUES (
                   NEW.id, 1, NEW.claim, NEW.normalized_claim, NEW.claim_hash,
                   NEW.scope_json, NEW.environment_name, NEW.environment_version
                 );
               END""",
            """CREATE TRIGGER factual_claim_revision_update
               AFTER UPDATE OF claim, normalized_claim, claim_hash, scope_json,
                               environment_name, environment_version
               ON factual_knowledge
               WHEN OLD.claim IS NOT NEW.claim
                 OR OLD.normalized_claim IS NOT NEW.normalized_claim
                 OR OLD.claim_hash IS NOT NEW.claim_hash
                 OR OLD.scope_json IS NOT NEW.scope_json
                 OR OLD.environment_name IS NOT NEW.environment_name
                 OR OLD.environment_version IS NOT NEW.environment_version
               BEGIN
                 INSERT INTO factual_claim_revisions(
                   knowledge_id, revision_number, claim, normalized_claim, claim_hash,
                   scope_json, environment_name, environment_version
                 )
                 SELECT NEW.id, COALESCE(MAX(revision_number), 0) + 1,
                        NEW.claim, NEW.normalized_claim, NEW.claim_hash, NEW.scope_json,
                        NEW.environment_name, NEW.environment_version
                 FROM factual_claim_revisions WHERE knowledge_id = NEW.id;
               END""",
            """CREATE TRIGGER factual_claim_revision_immutable
               BEFORE UPDATE ON factual_claim_revisions
               BEGIN SELECT RAISE(ABORT, 'factual claim revisions are immutable'); END""",
            """CREATE TRIGGER factual_claim_revision_delete_immutable
               BEFORE DELETE ON factual_claim_revisions
               BEGIN SELECT RAISE(ABORT, 'factual claim revisions are immutable'); END""",
        ),
    ),
(
        18,
        "factual-claim-domain-name",
        (
            """ALTER TABLE factual_knowledge
               ADD COLUMN domain_name TEXT NOT NULL DEFAULT 'python'
               CHECK(length(trim(domain_name)) BETWEEN 1 AND 64 AND domain_name = lower(domain_name))""",
            """ALTER TABLE factual_claim_revisions
               ADD COLUMN domain_name TEXT NOT NULL DEFAULT 'python'
               CHECK(length(trim(domain_name)) BETWEEN 1 AND 64 AND domain_name = lower(domain_name))""",
            "UPDATE factual_knowledge SET domain_name = environment_name",
            "DROP TRIGGER factual_claim_revision_immutable",
            "UPDATE factual_claim_revisions SET domain_name = environment_name",
            """CREATE TRIGGER factual_claim_revision_immutable
               BEFORE UPDATE ON factual_claim_revisions
               BEGIN SELECT RAISE(ABORT, 'factual claim revisions are immutable'); END""",
            "CREATE INDEX idx_factual_knowledge_domain_environment ON factual_knowledge(domain_name, environment_name, environment_version, lifecycle_status, evidence_level)",
            "DROP TRIGGER factual_claim_revision_insert",
            "DROP TRIGGER factual_claim_revision_update",
            """CREATE TRIGGER factual_claim_revision_insert
               AFTER INSERT ON factual_knowledge
               BEGIN
                 INSERT INTO factual_claim_revisions(
                   knowledge_id, revision_number, claim, normalized_claim, claim_hash,
                   scope_json, environment_name, environment_version, domain_name
                 ) VALUES (
                   NEW.id, 1, NEW.claim, NEW.normalized_claim, NEW.claim_hash,
                   NEW.scope_json, NEW.environment_name, NEW.environment_version, NEW.domain_name
                 );
               END""",
            """CREATE TRIGGER factual_claim_revision_update
               AFTER UPDATE OF claim, normalized_claim, claim_hash, scope_json,
                               environment_name, environment_version, domain_name
               ON factual_knowledge
               WHEN OLD.claim IS NOT NEW.claim
                 OR OLD.normalized_claim IS NOT NEW.normalized_claim
                 OR OLD.claim_hash IS NOT NEW.claim_hash
                 OR OLD.scope_json IS NOT NEW.scope_json
                 OR OLD.environment_name IS NOT NEW.environment_name
                 OR OLD.environment_version IS NOT NEW.environment_version
                 OR OLD.domain_name IS NOT NEW.domain_name
               BEGIN
                 INSERT INTO factual_claim_revisions(
                   knowledge_id, revision_number, claim, normalized_claim, claim_hash,
                   scope_json, environment_name, environment_version, domain_name
                 )
                 SELECT NEW.id, COALESCE(MAX(revision_number), 0) + 1,
                        NEW.claim, NEW.normalized_claim, NEW.claim_hash, NEW.scope_json,
                        NEW.environment_name, NEW.environment_version, NEW.domain_name
                 FROM factual_claim_revisions WHERE knowledge_id = NEW.id;
               END""",
        ),
    ),
(
        19,
        "factual-reverification-events",
        (
            """CREATE TABLE factual_knowledge_review_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE RESTRICT,
                event_type TEXT NOT NULL CHECK(event_type = 'reverification_due'),
                status_before TEXT NOT NULL CHECK(status_before = 'active'),
                status_after TEXT NOT NULL CHECK(status_after = 'needs_review'),
                due_at TEXT NOT NULL,
                source_hashes_json TEXT NOT NULL DEFAULT '[]',
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_factual_review_events_claim_created ON factual_knowledge_review_events(knowledge_id, created_at DESC, id DESC)",
            "CREATE INDEX idx_factual_review_events_created ON factual_knowledge_review_events(created_at DESC, id DESC)",
        ),
    ),
(
        21,
        "factual-knowledge-human-source-review",
        (
            """CREATE TABLE factual_knowledge_manual_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE RESTRICT,
                reviewer TEXT NOT NULL CHECK(reviewer = 'local_user'),
                action TEXT NOT NULL CHECK(action IN ('source_approved','source_rejected')),
                evidence_level_before TEXT NOT NULL,
                evidence_level_after TEXT NOT NULL,
                lifecycle_before TEXT NOT NULL,
                lifecycle_after TEXT NOT NULL,
                source_hashes_json TEXT NOT NULL DEFAULT '[]',
                review_note TEXT NOT NULL CHECK(length(trim(review_note)) >= 20),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_factual_manual_reviews_claim_created ON factual_knowledge_manual_reviews(knowledge_id, created_at DESC, id DESC)",
        ),
    ),
(
        23,
        "factual-source-reverification-checks",
        (
            """CREATE TABLE factual_source_checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE RESTRICT,
                evidence_id INTEGER NOT NULL REFERENCES factual_evidence(id) ON DELETE RESTRICT,
                claim_hash TEXT NOT NULL,
                source_ref TEXT NOT NULL,
                expected_source_hash TEXT NOT NULL,
                observed_content_hash TEXT,
                outcome TEXT NOT NULL CHECK(outcome IN ('unchanged','changed','unavailable','inconclusive')),
                note TEXT NOT NULL DEFAULT '',
                checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_factual_source_checks_claim_checked ON factual_source_checks(knowledge_id, checked_at DESC, id DESC)",
            "CREATE INDEX idx_factual_source_checks_outcome_checked ON factual_source_checks(outcome, checked_at DESC)",
        ),
    ),
(
        32,
        "factual-independent-oracle-audit",
        (
            """CREATE TABLE factual_oracle_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE RESTRICT,
                claim_hash TEXT NOT NULL CHECK(length(claim_hash) = 64),
                test_source_hash TEXT NOT NULL CHECK(length(test_source_hash) = 64),
                oracle_source_url TEXT NOT NULL CHECK(substr(oracle_source_url, 1, 8) = 'https://'),
                oracle_source_hash TEXT NOT NULL CHECK(length(oracle_source_hash) = 64),
                reviewer TEXT NOT NULL CHECK(reviewer = 'local_user'),
                review_note TEXT NOT NULL CHECK(length(trim(review_note)) >= 20),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_factual_oracle_reviews_claim_created ON factual_oracle_reviews(knowledge_id, created_at DESC, id DESC)",
            "CREATE INDEX idx_factual_oracle_reviews_test_hash ON factual_oracle_reviews(test_source_hash, claim_hash)"
        ),
    ),
(
        38,
        "factual-source-revalidation-history",
        (
            """CREATE TABLE IF NOT EXISTS factual_source_revalidation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                knowledge_id INTEGER NOT NULL REFERENCES factual_knowledge(id) ON DELETE RESTRICT,
                source_ref TEXT NOT NULL CHECK(length(trim(source_ref)) BETWEEN 1 AND 2048),
                outcome TEXT NOT NULL
                    CHECK(outcome IN ('baseline','unchanged','changed','excerpt_missing','unavailable','blocked')),
                previous_content_sha256 TEXT
                    CHECK(previous_content_sha256 IS NULL OR length(previous_content_sha256) = 64),
                current_content_sha256 TEXT
                    CHECK(current_content_sha256 IS NULL OR length(current_content_sha256) = 64),
                evidence_excerpt_sha256 TEXT
                    CHECK(evidence_excerpt_sha256 IS NULL OR length(evidence_excerpt_sha256) = 64),
                error_kind TEXT NOT NULL DEFAULT '',
                checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX IF NOT EXISTS idx_factual_source_revalidation_history_claim_created ON factual_source_revalidation_history(knowledge_id, checked_at DESC, id DESC)",
            "CREATE INDEX IF NOT EXISTS idx_factual_source_revalidation_history_source_created ON factual_source_revalidation_history(source_ref, checked_at DESC, id DESC)",
        ),
    ),
(
        49,
        "move-knowledge-source-index-to-knowledge-module",
        (
            "DROP TABLE knowledge_chunks_fts",
            "DROP TABLE knowledge_chunks",
            "DROP TABLE knowledge_sources",
        ),
    ),
(
        57,
        "move-factual-source-revalidation-history-to-knowledge-module",
        (
            "DROP TABLE factual_source_revalidation_history",
        ),
    ),

    (
        14,
        "preserve-legacy-research-feedback-data",
        (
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
        ),
    ),

)
LEGACY_MIGRATIONS = tuple(sorted(LEGACY_MIGRATIONS, key=lambda item: item[0]))
