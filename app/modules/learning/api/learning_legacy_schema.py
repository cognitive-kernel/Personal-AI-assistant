"""learning module-owned legacy schema migrations for the former shared Learning database.

The Host composes these versioned statements during backward-compatible legacy
database upgrades. Runtime module code uses its own private database and does
not import the shared legacy schema.
"""
LEGACY_MIGRATIONS = (
(
        2,
        "learning-job-quality-json",
        ("ALTER TABLE learning_jobs ADD COLUMN quality_json TEXT",),
    ),
(
        4,
        "learning-job-lesson-review-context",
        ("ALTER TABLE learning_jobs ADD COLUMN lesson_review_json TEXT",),
    ),
(
        10,
        "learning-semantic-assessment-reviews",
        (
            """CREATE TABLE assessment_semantic_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                attempt_id INTEGER NOT NULL UNIQUE REFERENCES assessment_attempts(id) ON DELETE CASCADE,
                job_id INTEGER NOT NULL REFERENCES learning_jobs(id) ON DELETE CASCADE,
                model TEXT NOT NULL,
                review_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""",
            "CREATE INDEX idx_assessment_semantic_reviews_job ON assessment_semantic_reviews(job_id, created_at DESC)",
        ),
    ),
(
        11,
        "learning-spaced-repetition-schedule",
        (
            """CREATE TABLE learning_review_schedule (
                topic_id INTEGER PRIMARY KEY REFERENCES learning_path_topics(id) ON DELETE CASCADE,
                repetitions INTEGER NOT NULL DEFAULT 0 CHECK(repetitions >= 0),
                interval_days INTEGER NOT NULL DEFAULT 0 CHECK(interval_days >= 0),
                ease_factor REAL NOT NULL DEFAULT 2.5 CHECK(ease_factor >= 1.3),
                due_at TEXT NOT NULL,
                last_reviewed_at TEXT NOT NULL,
                last_rating INTEGER NOT NULL CHECK(last_rating BETWEEN 0 AND 5),
                updated_at TEXT NOT NULL
            )""",
            """CREATE TABLE learning_review_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic_id INTEGER NOT NULL REFERENCES learning_path_topics(id) ON DELETE CASCADE,
                rating INTEGER NOT NULL CHECK(rating BETWEEN 0 AND 5),
                previous_interval_days INTEGER NOT NULL CHECK(previous_interval_days >= 0),
                interval_days INTEGER NOT NULL CHECK(interval_days >= 1),
                previous_ease_factor REAL NOT NULL CHECK(previous_ease_factor >= 1.3),
                ease_factor REAL NOT NULL CHECK(ease_factor >= 1.3),
                repetitions INTEGER NOT NULL CHECK(repetitions >= 0),
                due_at TEXT NOT NULL,
                reviewed_at TEXT NOT NULL
            )""",
            "CREATE INDEX idx_learning_review_schedule_due ON learning_review_schedule(due_at, topic_id)",
            "CREATE INDEX idx_learning_review_events_topic ON learning_review_events(topic_id, id DESC)",
        ),
    ),
(
        20,
        "learning-human-escalation-queue",
        (
            """CREATE TABLE learning_escalations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL UNIQUE REFERENCES task_queue(id) ON DELETE RESTRICT,
                job_id INTEGER NOT NULL REFERENCES learning_jobs(id) ON DELETE RESTRICT,
                reason TEXT NOT NULL CHECK(reason IN ('attempts_exhausted','permanent_failure','quality_rejected')),
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN ('pending','reviewed','dismissed')),
                attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts >= 0),
                max_attempts INTEGER NOT NULL DEFAULT 1 CHECK(max_attempts >= 1),
                error_summary TEXT NOT NULL DEFAULT '',
                review_note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                reviewed_at TEXT
            )""",
            "CREATE INDEX idx_learning_escalations_status ON learning_escalations(status, created_at DESC, id DESC)",
            "CREATE INDEX idx_learning_escalations_job ON learning_escalations(job_id, created_at DESC, id DESC)",
        ),
    ),
(
        22,
        "temporary-knowledge-candidate-staging",
        (
            """CREATE TABLE temporary_knowledge_candidates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL UNIQUE REFERENCES learning_jobs(id) ON DELETE CASCADE,
                topic TEXT NOT NULL,
                content TEXT NOT NULL,
                source_kind TEXT NOT NULL,
                source_urls_json TEXT NOT NULL DEFAULT '[]',
                content_sha256 TEXT NOT NULL CHECK(length(content_sha256) = 64),
                quality_report_json TEXT NOT NULL DEFAULT '{}',
                status TEXT NOT NULL DEFAULT 'awaiting_test'
                    CHECK(status IN ('awaiting_test','passed','failed')),
                test_plan_json TEXT NOT NULL DEFAULT '[]',
                test_results_json TEXT NOT NULL DEFAULT '[]',
                failure_reason TEXT NOT NULL DEFAULT '',
                promoted_knowledge_id INTEGER REFERENCES knowledge_items(id) ON DELETE SET NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_temporary_candidates_status ON temporary_knowledge_candidates(status, id DESC)",
            "CREATE INDEX idx_temporary_candidates_topic ON temporary_knowledge_candidates(topic, id DESC)",
        ),
    ),
(
        24,
        "learning-candidate-channel-run-ledger",
        (
            """CREATE TABLE learning_candidate_channel_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_id INTEGER NOT NULL
                    REFERENCES temporary_knowledge_candidates(id) ON DELETE RESTRICT,
                channel TEXT NOT NULL CHECK(channel IN ('research_web','peer_ai','sandbox')),
                idempotency_key TEXT NOT NULL CHECK(length(idempotency_key) BETWEEN 1 AND 128),
                candidate_content_sha256 TEXT NOT NULL CHECK(length(candidate_content_sha256) = 64),
                status TEXT NOT NULL DEFAULT 'running'
                    CHECK(status IN ('running','succeeded','failed','skipped')),
                result_json TEXT NOT NULL DEFAULT '{}',
                result_sha256 TEXT,
                error_code TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                finished_at TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(candidate_id, channel, idempotency_key),
                CHECK(
                    (status = 'running' AND finished_at IS NULL) OR
                    (status != 'running' AND finished_at IS NOT NULL)
                )
            )""",
            "CREATE INDEX idx_learning_candidate_channel_status ON learning_candidate_channel_runs(candidate_id, status, id)",
            "CREATE INDEX idx_learning_candidate_channel_finished ON learning_candidate_channel_runs(channel, finished_at DESC, id DESC)",
        ),
    ),
(
        25,
        "auditable-learning-source-sync",
        (
            """CREATE TABLE learning_source_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL REFERENCES learning_jobs(id) ON DELETE CASCADE,
                evidence_id INTEGER NOT NULL UNIQUE REFERENCES learning_evidence(id) ON DELETE CASCADE,
                source_ref TEXT NOT NULL CHECK(substr(source_ref, 1, 8) = 'https://'),
                source_title TEXT NOT NULL,
                snapshot_sha256 TEXT NOT NULL CHECK(length(snapshot_sha256) = 64),
                snapshot_chars INTEGER NOT NULL CHECK(snapshot_chars BETWEEN 1 AND 6000),
                captured_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE learning_source_sync_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_id INTEGER NOT NULL REFERENCES learning_source_snapshots(id) ON DELETE CASCADE,
                observed_sha256 TEXT NOT NULL CHECK(length(observed_sha256) IN (0, 64)),
                observed_chars INTEGER NOT NULL DEFAULT 0 CHECK(observed_chars BETWEEN 0 AND 6000),
                outcome TEXT NOT NULL CHECK(outcome IN ('unchanged', 'changed', 'unavailable')),
                observed_text TEXT CHECK(observed_text IS NULL OR length(observed_text) <= 6000),
                detail TEXT NOT NULL CHECK(length(detail) <= 500),
                checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                review_decision TEXT NOT NULL DEFAULT 'pending'
                    CHECK(review_decision IN ('pending', 'keep_lesson', 'regenerate_lesson', 'needs_manual_resolution')),
                review_note TEXT,
                reviewed_at TEXT,
                regeneration_job_id INTEGER REFERENCES learning_jobs(id) ON DELETE SET NULL,
                CHECK(
                    (review_decision = 'pending' AND review_note IS NULL AND reviewed_at IS NULL)
                    OR
                    (review_decision <> 'pending' AND length(trim(review_note)) >= 20 AND reviewed_at IS NOT NULL)
                )
            )""",
            "CREATE INDEX idx_learning_source_sync_snapshot_checked ON learning_source_sync_events(snapshot_id, checked_at DESC, id DESC)",
            "CREATE INDEX idx_learning_source_sync_decision ON learning_source_sync_events(review_decision, outcome, checked_at DESC)",
        ),
    ),
(
        26,
        "auditable-curriculum-evolution",
        (
            """CREATE TABLE curriculum_update_proposals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                path_id INTEGER NOT NULL REFERENCES learning_paths(id) ON DELETE CASCADE,
                trigger_topic_id INTEGER REFERENCES learning_path_topics(id) ON DELETE SET NULL,
                source_sync_event_id INTEGER REFERENCES learning_source_sync_events(id) ON DELETE SET NULL,
                proposal_type TEXT NOT NULL CHECK(proposal_type IN ('reinforce_topic', 'refresh_lesson')),
                proposed_topic TEXT NOT NULL CHECK(length(trim(proposed_topic)) BETWEEN 1 AND 300),
                rationale TEXT NOT NULL CHECK(length(trim(rationale)) BETWEEN 20 AND 1000),
                evidence_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending', 'accepted', 'rejected')),
                review_note TEXT,
                reviewed_at TEXT,
                applied_topic_id INTEGER REFERENCES learning_path_topics(id) ON DELETE SET NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK(
                    (status = 'pending' AND review_note IS NULL AND reviewed_at IS NULL)
                    OR
                    (status <> 'pending' AND length(trim(review_note)) >= 20 AND reviewed_at IS NOT NULL)
                ),
                CHECK(
                    (proposal_type = 'reinforce_topic' AND trigger_topic_id IS NOT NULL AND source_sync_event_id IS NULL)
                    OR
                    (proposal_type = 'refresh_lesson' AND trigger_topic_id IS NOT NULL AND source_sync_event_id IS NOT NULL)
                )
            )""",
            "CREATE INDEX idx_curriculum_proposals_path_status ON curriculum_update_proposals(path_id, status, id DESC)",
            "CREATE INDEX idx_curriculum_proposals_source_event ON curriculum_update_proposals(source_sync_event_id, status)",
        ),
    ),
(
        27,
        "explicit-learning-prerequisite-dag",
        (
            "ALTER TABLE learning_paths ADD COLUMN prerequisite_mode TEXT NOT NULL DEFAULT 'custom' CHECK(prerequisite_mode IN ('linear','custom'))",
            """CREATE TABLE learning_topic_prerequisites (
                topic_id INTEGER NOT NULL REFERENCES learning_path_topics(id) ON DELETE CASCADE,
                prerequisite_topic_id INTEGER NOT NULL REFERENCES learning_path_topics(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(topic_id, prerequisite_topic_id),
                CHECK(topic_id <> prerequisite_topic_id)
            )""",
            "CREATE INDEX idx_learning_prerequisites_by_topic ON learning_topic_prerequisites(topic_id, prerequisite_topic_id)",
            "CREATE INDEX idx_learning_prerequisites_by_prerequisite ON learning_topic_prerequisites(prerequisite_topic_id, topic_id)",
        ),
    ),
(
        28,
        "durable-learning-pipeline-budget",
        (
            """CREATE TABLE learning_pipeline_budgets (
                job_id INTEGER PRIMARY KEY REFERENCES learning_jobs(id) ON DELETE CASCADE,
                max_calls INTEGER NOT NULL CHECK(max_calls BETWEEN 1 AND 20),
                max_predict_tokens INTEGER NOT NULL CHECK(max_predict_tokens BETWEEN 1 AND 100000),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE learning_pipeline_budget_reservations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL REFERENCES learning_pipeline_budgets(job_id) ON DELETE CASCADE,
                stage TEXT NOT NULL CHECK(length(stage) BETWEEN 1 AND 80),
                calls_reserved INTEGER NOT NULL CHECK(calls_reserved BETWEEN 0 AND 20),
                predict_tokens_reserved INTEGER NOT NULL CHECK(predict_tokens_reserved BETWEEN 0 AND 100000),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(job_id, stage)
            )""",
            "CREATE INDEX idx_learning_budget_reservations_job ON learning_pipeline_budget_reservations(job_id, id)",
        ),
    ),
(
        29,
        "daily-global-learning-budget",
        (
            """CREATE TABLE learning_global_daily_budgets (
                budget_date TEXT PRIMARY KEY CHECK(length(budget_date) = 10),
                max_calls INTEGER NOT NULL CHECK(max_calls BETWEEN 1 AND 100000),
                max_predict_tokens INTEGER NOT NULL CHECK(max_predict_tokens BETWEEN 1 AND 100000000),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE learning_global_budget_reservations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                budget_date TEXT NOT NULL REFERENCES learning_global_daily_budgets(budget_date) ON DELETE RESTRICT,
                job_id INTEGER NOT NULL REFERENCES learning_jobs(id) ON DELETE CASCADE,
                stage TEXT NOT NULL CHECK(length(stage) BETWEEN 1 AND 80),
                calls_reserved INTEGER NOT NULL CHECK(calls_reserved BETWEEN 0 AND 20),
                predict_tokens_reserved INTEGER NOT NULL CHECK(predict_tokens_reserved BETWEEN 0 AND 100000),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(budget_date, job_id, stage)
            )""",
            "CREATE INDEX idx_learning_global_budget_date ON learning_global_budget_reservations(budget_date, id)",
            "CREATE INDEX idx_learning_global_budget_job ON learning_global_budget_reservations(job_id, id)",
        ),
    ),
(
        31,
        "auditable-candidate-review-evidence",
        (
            "ALTER TABLE temporary_knowledge_candidates ADD COLUMN trust_level TEXT NOT NULL DEFAULT 'L0' CHECK(trust_level IN ('L0','L1','L2','L3','L-1'))",
            "ALTER TABLE temporary_knowledge_candidates ADD COLUMN learning_status TEXT NOT NULL DEFAULT 'unverified' CHECK(learning_status IN ('unverified','model_consensus','tested','human_verified','failed','conflicting','superseded'))",
            "ALTER TABLE temporary_knowledge_candidates ADD COLUMN supersedes_candidate_id INTEGER REFERENCES temporary_knowledge_candidates(id) ON DELETE SET NULL",
            "ALTER TABLE temporary_knowledge_candidates ADD COLUMN replaced_by_candidate_id INTEGER REFERENCES temporary_knowledge_candidates(id) ON DELETE SET NULL",
            "ALTER TABLE learning_candidate_channel_runs ADD COLUMN attempt_generation INTEGER NOT NULL DEFAULT 1 CHECK(attempt_generation >= 1)",
            """CREATE TABLE knowledge_review_evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_id INTEGER NOT NULL REFERENCES temporary_knowledge_candidates(id) ON DELETE CASCADE,
                evidence_kind TEXT NOT NULL CHECK(evidence_kind IN ('supporting','contradicting','context','application')),
                source_url TEXT NOT NULL,
                source_title TEXT NOT NULL DEFAULT '',
                source_sha256 TEXT NOT NULL CHECK(length(source_sha256) = 64),
                excerpt TEXT NOT NULL,
                reliability_note TEXT NOT NULL DEFAULT '',
                fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(candidate_id, source_url, source_sha256)
            )""",
            """CREATE TABLE knowledge_peer_consultations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_id INTEGER NOT NULL REFERENCES temporary_knowledge_candidates(id) ON DELETE CASCADE,
                provider TEXT NOT NULL,
                model_name TEXT NOT NULL DEFAULT '',
                prompt TEXT NOT NULL,
                prompt_version TEXT NOT NULL DEFAULT 'legacy_unversioned',
                response TEXT NOT NULL,
                claims_json TEXT NOT NULL DEFAULT '[]',
                citations_json TEXT NOT NULL DEFAULT '[]',
                stance TEXT NOT NULL DEFAULT 'mixed' CHECK(stance IN ('supports','contradicts','mixed','insufficient_evidence')),
                independence_note TEXT NOT NULL DEFAULT '',
                response_sha256 TEXT NOT NULL CHECK(length(response_sha256) = 64),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(candidate_id, provider, model_name, response_sha256, prompt_version)
            )""",
            """CREATE TABLE knowledge_review_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_id INTEGER NOT NULL REFERENCES temporary_knowledge_candidates(id) ON DELETE CASCADE,
                channel TEXT NOT NULL CHECK(channel IN ('web_research','peer_ai','sandbox')),
                status TEXT NOT NULL CHECK(status IN ('completed','unavailable','unconfigured','failed','no_examples','sandbox_unconfigured')),
                provider TEXT NOT NULL DEFAULT '',
                details_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_review_evidence_candidate ON knowledge_review_evidence(candidate_id, evidence_kind, id)",
            "CREATE INDEX idx_peer_consultations_candidate ON knowledge_peer_consultations(candidate_id, id)",
            "CREATE INDEX idx_review_attempts_candidate ON knowledge_review_attempts(candidate_id, channel, id)"
        ),
    ),
(
        35,
        "evidence-reviewed-learning-causal-graph",
        (
            """CREATE TABLE learning_knowledge_graph_edges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_knowledge_id INTEGER NOT NULL REFERENCES knowledge_items(id) ON DELETE RESTRICT,
                target_knowledge_id INTEGER NOT NULL REFERENCES knowledge_items(id) ON DELETE RESTRICT,
                relation_type TEXT NOT NULL CHECK(relation_type IN ('supports','causes','depends_on','contradicts','supersedes')),
                source_url TEXT NOT NULL CHECK(substr(source_url, 1, 8) = 'https://'),
                source_excerpt TEXT NOT NULL CHECK(length(trim(source_excerpt)) BETWEEN 20 AND 1000),
                source_sha256 TEXT NOT NULL CHECK(length(source_sha256) = 64),
                status TEXT NOT NULL DEFAULT 'proposed' CHECK(status IN ('proposed','accepted','conflicting','rejected')),
                review_json TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                reviewed_at TEXT,
                CHECK(source_knowledge_id <> target_knowledge_id),
                UNIQUE(source_knowledge_id, target_knowledge_id, relation_type, source_sha256)
            )""",
            "CREATE INDEX idx_learning_graph_source ON learning_knowledge_graph_edges(source_knowledge_id, status, relation_type)",
            "CREATE INDEX idx_learning_graph_target ON learning_knowledge_graph_edges(target_knowledge_id, status, relation_type)",
        ),
    ),
(
        36,
        "chrome-chatgpt-learning-phase-one",
        (
            """CREATE TABLE browser_learning_courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL CHECK(length(trim(topic)) BETWEEN 1 AND 300),
                title TEXT,
                cdp_url TEXT NOT NULL CHECK(cdp_url LIKE 'http://127.0.0.1:%' OR cdp_url LIKE 'http://localhost:%' OR cdp_url LIKE 'http://[::1]:%'),
                max_lessons INTEGER NOT NULL CHECK(max_lessons BETWEEN 1 AND 40),
                outline_json TEXT,
                outline_sha256 TEXT CHECK(outline_sha256 IS NULL OR length(outline_sha256) = 64),
                status TEXT NOT NULL DEFAULT 'queued'
                    CHECK(status IN ('queued','running','completed','failed','interrupted')),
                error TEXT CHECK(error IS NULL OR length(error) <= 1000),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE browser_learning_lessons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER NOT NULL REFERENCES browser_learning_courses(id) ON DELETE CASCADE,
                position INTEGER NOT NULL CHECK(position BETWEEN 1 AND 40),
                topic TEXT NOT NULL CHECK(length(trim(topic)) BETWEEN 1 AND 300),
                status TEXT NOT NULL DEFAULT 'queued'
                    CHECK(status IN ('queued','running','completed','failed')),
                trust_status TEXT NOT NULL DEFAULT 'unverified'
                    CHECK(trust_status IN ('unverified','accepted','rejected')),
                content TEXT,
                source_url TEXT CHECK(source_url IS NULL OR source_url = 'https://chatgpt.com/' OR source_url = 'https://chat.openai.com/' OR source_url LIKE 'https://chatgpt.com/%' OR source_url LIKE 'https://chat.openai.com/%'),
                prompt_sha256 TEXT CHECK(prompt_sha256 IS NULL OR length(prompt_sha256) = 64),
                content_sha256 TEXT CHECK(content_sha256 IS NULL OR length(content_sha256) = 64),
                error TEXT CHECK(error IS NULL OR length(error) <= 1000),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(course_id, position)
            )""",
            "CREATE INDEX idx_browser_learning_courses_status ON browser_learning_courses(status, id DESC)",
            "CREATE INDEX idx_browser_learning_lessons_course ON browser_learning_lessons(course_id, position)",
            "CREATE INDEX idx_browser_learning_lessons_status ON browser_learning_lessons(status, course_id)",
        ),
    ),
(
        37,
        "deterministic-learning-assessment-rubric-and-idempotency",
        (
            "ALTER TABLE assessment_attempts ADD COLUMN result_details_json TEXT NOT NULL DEFAULT '{}'",
            "ALTER TABLE assessment_attempts ADD COLUMN idempotency_key TEXT",
            "CREATE UNIQUE INDEX idx_assessment_attempts_idempotency ON assessment_attempts(job_id, idempotency_key) WHERE idempotency_key IS NOT NULL",
            """ALTER TABLE learning_path_topics ADD COLUMN latest_score_kind TEXT NOT NULL
               DEFAULT 'legacy_unknown'
               CHECK(latest_score_kind IN ('legacy_unknown','learner_rubric','legacy_exact_match','manual_override'))""",
        ),
    ),
(
        39,
        "learning-path-assessment-source-provenance",
        (
            """ALTER TABLE learning_path_topics ADD COLUMN latest_score_source TEXT NOT NULL
               DEFAULT 'legacy_unknown'
               CHECK(latest_score_source IN ('legacy_unknown','learner_rubric','legacy_exact_match','sandbox_practical_v1','manual_override'))""",
            "UPDATE learning_path_topics SET latest_score_source=latest_score_kind",
        ),
    ),
(
        40,
        "browser-learning-worker-lease",
        (
            """CREATE TABLE browser_learning_worker_lease (
                lease_name TEXT PRIMARY KEY CHECK(lease_name='browser-learning'),
                owner_token TEXT NOT NULL,
                lease_until REAL NOT NULL,
                heartbeat_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_browser_learning_worker_lease_until ON browser_learning_worker_lease(lease_until)",
        ),
    ),
(
        41,
        "browser-learning-bounded-retry-schedule",
        (
            "ALTER TABLE browser_learning_courses ADD COLUMN retry_count INTEGER NOT NULL DEFAULT 0 CHECK(retry_count >= 0)",
            "ALTER TABLE browser_learning_courses ADD COLUMN next_retry_at TEXT",
            "CREATE INDEX idx_browser_learning_retry_schedule ON browser_learning_courses(status, next_retry_at, id)",
        ),
    ),
(
        42,
        "research-first-learning-curriculum-provenance",
        (
            """CREATE TABLE learning_path_research (
                path_id INTEGER PRIMARY KEY REFERENCES learning_paths(id) ON DELETE CASCADE,
                requested_topic TEXT NOT NULL CHECK(length(trim(requested_topic)) BETWEEN 1 AND 300),
                outline_json TEXT NOT NULL,
                outline_sha256 TEXT NOT NULL CHECK(length(outline_sha256) = 64),
                model_name TEXT NOT NULL CHECK(length(trim(model_name)) BETWEEN 1 AND 200),
                model_selection_json TEXT NOT NULL DEFAULT '{}',
                source_count INTEGER NOT NULL CHECK(source_count >= 3),
                sources_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_learning_path_research_created ON learning_path_research(created_at DESC, path_id)",
        ),
    ),
(
        43,
        "version-aware-learning-topic-provenance",
        (
            "ALTER TABLE learning_path_topics ADD COLUMN applicability_json TEXT NOT NULL DEFAULT '{}'",
            "ALTER TABLE learning_path_topics ADD COLUMN source_urls_json TEXT NOT NULL DEFAULT '[]'",
            "ALTER TABLE learning_path_topics ADD COLUMN hierarchy_path TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE learning_path_topics ADD COLUMN depth INTEGER NOT NULL DEFAULT 0 CHECK(depth >= 0)",
        ),
    ),
(
        44,
        "automatic-learning-release-watch",
        (
            """CREATE TABLE learning_release_watch (
                path_id INTEGER PRIMARY KEY REFERENCES learning_path_research(path_id) ON DELETE CASCADE,
                status TEXT NOT NULL DEFAULT 'active'
                    CHECK(status IN ('active', 'superseded', 'paused')),
                last_checked_at TEXT,
                next_check_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                last_source_fingerprint TEXT NOT NULL DEFAULT '',
                last_task_id INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_learning_release_watch_due ON learning_release_watch(status, next_check_at, path_id)",
            """INSERT INTO learning_release_watch(path_id, status, next_check_at)
               SELECT path_id, 'active', CURRENT_TIMESTAMP FROM learning_path_research""",
        ),
    ),
(
        45,
        "unverified-chat-learning-candidates",
        (
            """CREATE TABLE learning_chat_candidates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL CHECK(conversation_id > 0),
                message_id INTEGER NOT NULL CHECK(message_id > 0),
                user_message_id INTEGER NOT NULL CHECK(user_message_id > 0),
                task_id INTEGER,
                source_kind TEXT NOT NULL CHECK(source_kind IN ('chat_answer','research_answer')),
                topic_hint TEXT NOT NULL CHECK(length(trim(topic_hint)) BETWEEN 1 AND 300),
                content TEXT NOT NULL CHECK(length(trim(content)) > 0),
                content_sha256 TEXT NOT NULL CHECK(length(content_sha256) = 64),
                provenance_json TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'unverified'
                    CHECK(status IN ('unverified','reviewed','promoted','dismissed')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(conversation_id, message_id)
            )""",
            "CREATE INDEX idx_learning_chat_candidates_status ON learning_chat_candidates(status, created_at DESC, id DESC)",
            "CREATE INDEX idx_learning_chat_candidates_topic ON learning_chat_candidates(topic_hint, created_at DESC)",
        ),
    ),
(
        46,
        "complete-curriculum-source-body-retention",
        (
            """CREATE TABLE learning_research_source_text (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL CHECK(task_id > 0),
                path_id INTEGER REFERENCES learning_paths(id) ON DELETE CASCADE,
                source_url TEXT NOT NULL CHECK(length(trim(source_url)) BETWEEN 1 AND 2048),
                content_sha256 TEXT NOT NULL CHECK(length(content_sha256) = 64),
                content TEXT NOT NULL CHECK(length(trim(content)) > 0),
                provenance_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(task_id, source_url, content_sha256)
            )""",
            "CREATE INDEX idx_learning_research_source_text_task ON learning_research_source_text(task_id, source_url)",
            "CREATE INDEX idx_learning_research_source_text_path ON learning_research_source_text(path_id, source_url)",
        ),
    ),
(
        47,
        "durable-subject-map-and-release-coverage-ledger",
        (
            """CREATE TABLE learning_path_coverage (
                path_id INTEGER PRIMARY KEY REFERENCES learning_path_research(path_id) ON DELETE CASCADE,
                subject_map_json TEXT NOT NULL DEFAULT '[]',
                release_ledger_json TEXT NOT NULL DEFAULT '[]',
                unresolved_gaps_json TEXT NOT NULL DEFAULT '[]',
                coverage_audit_json TEXT NOT NULL DEFAULT '{}',
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ),
    ),
(
        58,
        "detach-learning-escalations-from-host-task-queue",
        (
            """CREATE TABLE learning_escalations_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL UNIQUE CHECK(task_id > 0),
                job_id INTEGER NOT NULL REFERENCES learning_jobs(id) ON DELETE RESTRICT,
                reason TEXT NOT NULL CHECK(reason IN ('attempts_exhausted','permanent_failure','quality_rejected')),
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN ('pending','reviewed','dismissed')),
                attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts >= 0),
                max_attempts INTEGER NOT NULL DEFAULT 1 CHECK(max_attempts >= 1),
                error_summary TEXT NOT NULL DEFAULT '',
                review_note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                reviewed_at TEXT
            )""",
            """INSERT INTO learning_escalations_new(
                   id, task_id, job_id, reason, status, attempts, max_attempts,
                   error_summary, review_note, created_at, updated_at, reviewed_at
               )
               SELECT id, task_id, job_id, reason, status, attempts, max_attempts,
                      error_summary, review_note, created_at, updated_at, reviewed_at
               FROM learning_escalations""",
            "DROP TABLE learning_escalations",
            "ALTER TABLE learning_escalations_new RENAME TO learning_escalations",
            "CREATE INDEX idx_learning_escalations_status ON learning_escalations(status, created_at DESC, id DESC)",
            "CREATE INDEX idx_learning_escalations_job ON learning_escalations(job_id, created_at DESC, id DESC)",
        ),
    ),
)


# This exact fingerprint was captured by the read-only target-host diagnostic on
# 2026-10-18. It is accepted only as a migration source, never as an already
# current schema. The fixture and row-preserving conversion are regression-tested.
_KNOWLEDGE_FACTUAL_TRANSFERRED: set[tuple[str, str]] = set()

LEGACY_LEARNING_SCHEMA_FINGERPRINT = "8932fae6e02d89dfb8230f4dc9becce3cc0e86c53d4b6b90c49652b1c6b9b83b"
_LEGACY_LEARNING_DATA_TABLES = (
    "assessment_attempts",
    "chat_feedback",
    "knowledge_chunks",
    "knowledge_items",
    "knowledge_sources",
    "learning_evidence",
    "learning_experience_versions",
    "learning_experiences",
    "learning_jobs",
    "learning_path_topics",
    "learning_paths",
    "learning_source_text",
    "lesson_reviews",
)
_LEGACY_COPY_ORDER = (
    "learning_paths",
    "learning_path_topics",
    "learning_jobs",
    "learning_evidence",
    "learning_source_text",
    "knowledge_items",
    "assessment_attempts",
    "lesson_reviews",
    "chat_feedback",
)

LEGACY_MIGRATIONS = tuple(sorted((
    *LEGACY_MIGRATIONS,
    (
        1,
        "learning-initial",
        (
            """CREATE TABLE learning_paths (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                curriculum_slug TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE learning_path_topics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                path_id INTEGER NOT NULL REFERENCES learning_paths(id) ON DELETE CASCADE,
                topic TEXT NOT NULL,
                position INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                latest_score REAL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(path_id, topic),
                UNIQUE(path_id, position)
            )""",
            """CREATE TABLE learning_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                status TEXT NOT NULL,
                source_kind TEXT NOT NULL,
                lesson TEXT,
                assessment_json TEXT,
                error TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE learning_evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL REFERENCES learning_jobs(id) ON DELETE CASCADE,
                evidence_type TEXT NOT NULL,
                source_ref TEXT NOT NULL,
                content_hash TEXT,
                note TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE learning_source_text (
                job_id INTEGER PRIMARY KEY REFERENCES learning_jobs(id) ON DELETE CASCADE,
                content TEXT NOT NULL
            )""",
            """CREATE TABLE knowledge_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                content TEXT NOT NULL,
                source_kind TEXT NOT NULL,
                version INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'unverified',
                job_id INTEGER NOT NULL UNIQUE REFERENCES learning_jobs(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(topic, version)
            )""",
            """CREATE TABLE assessment_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL REFERENCES learning_jobs(id) ON DELETE CASCADE,
                answers_json TEXT NOT NULL,
                score REAL NOT NULL,
                correct_count INTEGER NOT NULL,
                question_count INTEGER NOT NULL,
                scoring_method TEXT NOT NULL DEFAULT 'normalized_exact_match',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE lesson_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL REFERENCES learning_jobs(id) ON DELETE CASCADE,
                outcomes_json TEXT NOT NULL,
                value_rating INTEGER NOT NULL CHECK(value_rating BETWEEN 1 AND 5),
                takeaway TEXT NOT NULL DEFAULT '',
                issues TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_learning_jobs_status ON learning_jobs(status)",
            "CREATE INDEX idx_knowledge_topic ON knowledge_items(topic, version DESC)",
            "CREATE INDEX idx_assessment_attempts_job ON assessment_attempts(job_id, id DESC)",
            "CREATE INDEX idx_lesson_reviews_job ON lesson_reviews(job_id, id DESC)",
            "CREATE INDEX idx_path_topics_status ON learning_path_topics(path_id, status, position)",
        ),
    ),
    (
        3,
        "learning-path-topic-and-task-idempotency",
        (
            "ALTER TABLE learning_jobs ADD COLUMN path_topic_id INTEGER REFERENCES learning_path_topics(id) ON DELETE SET NULL",
            "CREATE INDEX idx_learning_jobs_path_topic ON learning_jobs(path_topic_id, status)",
        ),
    ),
    (
        14,
        "preserve-legacy-research-feedback-data",
        (
            """CREATE TABLE chat_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                answer TEXT NOT NULL,
                rating TEXT NOT NULL CHECK(rating IN ('helpful','unhelpful')),
                correction TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_chat_feedback_rating ON chat_feedback(rating, id DESC)",
        ),
    ),
    (
        15,
        "task-runtime-schema-moved-to-private-store-v1",
        ("SELECT 1",),
    ),
    (
        48,
        "task-runtime-lease-schema-moved-to-private-store-v1",
        ("SELECT 1",),
    ),
    (
        34,
        "multi-evidence-temporary-knowledge-review",
        (
            """CREATE TABLE knowledge_candidate_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_id INTEGER NOT NULL REFERENCES temporary_knowledge_candidates(id) ON DELETE CASCADE,
                candidate_sha256 TEXT NOT NULL CHECK(length(candidate_sha256) = 64),
                review_kind TEXT NOT NULL CHECK(review_kind IN ('source','ai_review','test_review')),
                verdict TEXT NOT NULL CHECK(verdict IN ('supports','contradicts','inconclusive')),
                reviewer_id TEXT NOT NULL CHECK(length(trim(reviewer_id)) BETWEEN 1 AND 200),
                model_id TEXT,
                source_url TEXT,
                source_host TEXT,
                source_sha256 TEXT CHECK(source_sha256 IS NULL OR length(source_sha256) = 64),
                input_sha256 TEXT CHECK(input_sha256 IS NULL OR length(input_sha256) = 64),
                output_sha256 TEXT CHECK(output_sha256 IS NULL OR length(output_sha256) = 64),
                note TEXT NOT NULL CHECK(length(trim(note)) BETWEEN 20 AND 2000),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK(
                    (review_kind = 'source' AND source_url IS NOT NULL
                     AND substr(source_url, 1, 8) = 'https://'
                     AND source_host IS NOT NULL AND source_sha256 IS NOT NULL)
                    OR review_kind <> 'source'
                ),
                CHECK(review_kind <> 'ai_review' OR
                      (model_id IS NOT NULL AND input_sha256 IS NOT NULL AND output_sha256 IS NOT NULL)),
                CHECK(review_kind <> 'test_review' OR
                      (input_sha256 IS NOT NULL AND output_sha256 IS NOT NULL))
            )""",
            "CREATE INDEX idx_candidate_reviews_candidate ON knowledge_candidate_reviews(candidate_id, created_at DESC, id DESC)",
            "CREATE INDEX idx_candidate_reviews_verdict ON knowledge_candidate_reviews(candidate_id, verdict, review_kind)",
        ),
    ),

), key=lambda item: item[0]))
