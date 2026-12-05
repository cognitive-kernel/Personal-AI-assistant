"""Learning-owned compatibility reader for retained legacy knowledge records.

The source table remains in the legacy Learning database during migration.
The connection factory is injected by Host; this module owns the query contract
and returns a bounded, typed record without importing Host or Experience.
"""
from __future__ import annotations

from typing import Any, Callable, Mapping


def get_retained_knowledge_item(
    knowledge_id: int,
    *,
    connection_factory: Callable[[], Any],
) -> dict[str, Any] | None:
    if isinstance(knowledge_id, bool) or not isinstance(knowledge_id, int) or knowledge_id < 1:
        raise ValueError("knowledge_id must be a positive integer.")
    if not callable(connection_factory):
        raise TypeError("connection_factory must be callable.")
    with connection_factory() as connection:
        row = connection.execute(
            """SELECT id,topic,content,version,status
               FROM knowledge_items WHERE id=?""",
            (knowledge_id,),
        ).fetchone()
    if row is None:
        return None
    record: Mapping[str, Any] = dict(row)
    if (
        isinstance(record.get("id"), bool) or not isinstance(record.get("id"), int)
        or isinstance(record.get("version"), bool) or not isinstance(record.get("version"), int)
        or not isinstance(record.get("topic"), str)
        or not isinstance(record.get("content"), str)
        or not isinstance(record.get("status"), str)
    ):
        raise ValueError("Learning returned a malformed retained-knowledge record.")
    return dict(record)


__all__ = ["get_retained_knowledge_item"]
