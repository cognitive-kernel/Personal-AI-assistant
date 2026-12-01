"""Public persistence boundary for Knowledge-owned factual records."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator
import sqlite3

from . import database, schema


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    """Open a transaction against Knowledge's private, migrated database."""
    schema.initialize_store()
    with database.connection() as owned_connection:
        yield owned_connection
