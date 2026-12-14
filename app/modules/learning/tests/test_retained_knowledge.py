from __future__ import annotations

import sqlite3
from contextlib import contextmanager

import pytest

from app.modules.learning.retained_knowledge import get_retained_knowledge_item


def test_retained_knowledge_reader_uses_injected_learning_connection(tmp_path):
    path = tmp_path / "learning-legacy.sqlite3"
    connection = sqlite3.connect(path)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute(
            """CREATE TABLE knowledge_items(
                id INTEGER PRIMARY KEY, topic TEXT NOT NULL, content TEXT NOT NULL,
                version INTEGER NOT NULL, status TEXT NOT NULL
            )"""
        )
        connection.execute(
            "INSERT INTO knowledge_items(id,topic,content,version,status) VALUES(1,?,?,2,?)",
            ("Python", "Retained fact", "retained_after_review"),
        )
        connection.commit()
    finally:
        connection.close()

    @contextmanager
    def connect():
        connection = sqlite3.connect(path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
        finally:
            connection.close()

    item = get_retained_knowledge_item(1, connection_factory=connect)
    assert item == {
        "id": 1, "topic": "Python", "content": "Retained fact",
        "version": 2, "status": "retained_after_review",
    }
    assert get_retained_knowledge_item(2, connection_factory=connect) is None


def test_retained_knowledge_reader_rejects_invalid_id_and_provider():
    with pytest.raises(ValueError):
        get_retained_knowledge_item(True, connection_factory=lambda: None)
    with pytest.raises(TypeError):
        get_retained_knowledge_item(1, connection_factory=None)
