"""Connection helper and schema for the task tree SQLite database."""
from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from scripts.py.func.config import TREE_DB_FILE

_SCHEMA = """
CREATE TABLE IF NOT EXISTS tree_nodes (
    uuid TEXT PRIMARY KEY,
    parent_uuid TEXT,
    project TEXT NOT NULL DEFAULT '',
    position INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (parent_uuid) REFERENCES tree_nodes (uuid) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_tree_nodes_parent ON tree_nodes (parent_uuid, position);
CREATE INDEX IF NOT EXISTS idx_tree_nodes_project ON tree_nodes (project, position);
"""


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    # Separate SQLite file (not taskchampion.sqlite3) to avoid any
    # interference with Taskwarrior's own migrations and file locks.
    TREE_DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(TREE_DB_FILE)
    # SQLite disables foreign key enforcement per connection by default;
    # required here so deleting a parent row cascades to all descendants
    # at any depth (see remove_node).
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        conn.executescript(_SCHEMA)
        yield conn
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        raise
    finally:
        conn.close()

