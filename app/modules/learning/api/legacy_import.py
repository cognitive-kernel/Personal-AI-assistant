"""Learning-owned legacy table inventory and copy order.

The Host may coordinate a verified legacy database upgrade, but table ownership
and the Learning table copy order are defined by the Learning module.
"""
LEGACY_DATA_TABLES = (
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

LEGACY_COPY_ORDER = (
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
