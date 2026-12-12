from learning_module.api.legacy_import import LEGACY_COPY_ORDER, LEGACY_DATA_TABLES


def test_learning_legacy_copy_inventory_excludes_other_module_owned_tables():
    assert LEGACY_DATA_TABLES == (
        "assessment_attempts",
        "chat_feedback",
        "knowledge_items",
        "learning_evidence",
        "learning_jobs",
        "learning_path_topics",
        "learning_paths",
        "learning_source_text",
        "lesson_reviews",
    )
    assert set(LEGACY_COPY_ORDER) <= set(LEGACY_DATA_TABLES)
    assert not {
        "knowledge_sources",
        "knowledge_chunks",
        "learning_experiences",
        "learning_experience_versions",
    } & set(LEGACY_COPY_ORDER)
