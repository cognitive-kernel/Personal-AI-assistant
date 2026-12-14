"""Host-owned migrations for the retired, shared Learning database.

These migrations exist only to recognize and upgrade the former monolithic
store before module cutover. They are never used to initialize a module-private
database; each module owns its own current schema and migration runner.
"""
LEGACY_LEARNING_MIGRATIONS = (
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
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_learning_jobs_status ON learning_jobs(status)",
            "CREATE INDEX idx_knowledge_topic ON knowledge_items(topic, version DESC)",
            "CREATE INDEX idx_assessment_attempts_job ON assessment_attempts(job_id, id DESC)",
            "CREATE INDEX idx_lesson_reviews_job ON lesson_reviews(job_id, id DESC)",
            "CREATE INDEX idx_path_topics_status ON learning_path_topics(path_id, status, position)",
            "CREATE INDEX idx_task_queue_ready ON task_queue(status, scheduled_at, priority DESC, id)",
            "CREATE INDEX idx_task_queue_lease ON task_queue(status, lease_expires_at)",
        ),
    ),
    (
        3,
        "learning-path-topic-and-task-idempotency",
        (
            "ALTER TABLE learning_jobs ADD COLUMN path_topic_id INTEGER REFERENCES learning_path_topics(id) ON DELETE SET NULL",
            "ALTER TABLE task_queue ADD COLUMN dedupe_key TEXT",
            "CREATE INDEX idx_learning_jobs_path_topic ON learning_jobs(path_topic_id, status)",
            "CREATE UNIQUE INDEX idx_task_queue_dedupe_key ON task_queue(dedupe_key) WHERE dedupe_key IS NOT NULL",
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
            "CREATE INDEX idx_chat_feedback_rating ON chat_feedback(rating, id DESC)",
            "CREATE INDEX idx_knowledge_chunks_source ON knowledge_chunks(source_id, chunk_index)",
        ),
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
            "ALTER TABLE learning_experiences ADD COLUMN originating_knowledge_id INTEGER REFERENCES knowledge_items(id) ON DELETE SET NULL",
            "CREATE INDEX idx_experiences_originating_knowledge ON learning_experiences(originating_knowledge_id, id DESC)",
        ),
    ),
)
