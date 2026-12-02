from app.modules.knowledge import factual_knowledge, repository, schema


def test_legacy_learning_store_transfer_is_verified_and_idempotent(tmp_path, monkeypatch):
    legacy_path = tmp_path / "legacy-learning.sqlite3"
    knowledge_path = tmp_path / "knowledge.sqlite3"

    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(legacy_path))
    schema.initialize_store()
    with repository.connection() as connection:
        claim_id = factual_knowledge.create_claim(
            connection,
            "A Python list is a mutable sequence.",
            environment_name="python",
            environment_version="3.12",
            scope={"topic": "Python lists"},
        )

    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(knowledge_path))
    copied = factual_knowledge.import_legacy_learning_store(str(legacy_path))
    assert copied["factual_knowledge"] == 1
    assert copied["factual_claim_revisions"] == 1
    assert all(
        copied[table] == 0
        for table in copied
        if table not in {"factual_knowledge", "factual_claim_revisions"}
    )

    with repository.connection() as connection:
        claim = connection.execute(
            "SELECT id, claim, evidence_level, lifecycle_status FROM factual_knowledge WHERE id=?",
            (claim_id,),
        ).fetchone()
    assert tuple(claim) == (
        claim_id,
        "A Python list is a mutable sequence.",
        "L0_raw",
        "unverified",
    )

    assert factual_knowledge.import_legacy_learning_store(str(legacy_path)) == copied
    with repository.connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM factual_knowledge").fetchone()[0] == 1
