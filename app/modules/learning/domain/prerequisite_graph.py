"""Pure graph algorithms for Learning topic prerequisites."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable


Edge = tuple[int, int]


def prerequisite_ancestors(topic_id: int, edges: Iterable[Edge]) -> set[int]:
    """Return all transitive prerequisite IDs reachable from a topic."""
    adjacency: dict[int, set[int]] = defaultdict(set)
    for child_id, prerequisite_id in edges:
        adjacency[child_id].add(prerequisite_id)

    found: set[int] = set()
    pending = list(adjacency.get(topic_id, ()))
    while pending:
        current = pending.pop()
        if current in found:
            continue
        found.add(current)
        pending.extend(adjacency.get(current, ()))
    return found


def validate_prerequisite_update(
    topic_id: int,
    prerequisite_ids: Iterable[int],
    existing_edges: Iterable[Edge],
) -> None:
    """Reject a proposed topic-to-prerequisite update when it closes a directed cycle.

    Existing outgoing edges for topic_id are excluded because the caller replaces
    that topic's edge set atomically after validation.
    """
    retained_edges = [
        (child_id, prerequisite_id)
        for child_id, prerequisite_id in existing_edges
        if child_id != topic_id
    ]
    for prerequisite_id in prerequisite_ids:
        if topic_id in prerequisite_ancestors(prerequisite_id, retained_edges):
            raise ValueError("Prerequisite update would create a cycle.")
