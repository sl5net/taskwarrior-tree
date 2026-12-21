# ---
"""Assign or change a task's parent, appending it to the new sibling scope."""
from __future__ import annotations

from scripts.py.func.treedb.connect import connect


def set_parent(uuid: str, parent_uuid: str | None, project: str = "") -> None:
    with connect() as conn:
        if parent_uuid is not None:
            scope_filter = "parent_uuid = ?"
            scope_arg = parent_uuid
        else:
            scope_filter = "parent_uuid IS NULL AND project = ?"
            scope_arg = project
        row = conn.execute(
            f"SELECT COALESCE(MAX(position), -1) FROM tree_nodes WHERE {scope_filter}",
            (scope_arg,),
        ).fetchone()
        next_position = row[0] + 1
        conn.execute(
            """
            INSERT INTO tree_nodes (uuid, parent_uuid, project, position)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (uuid) DO UPDATE SET
                parent_uuid = excluded.parent_uuid,
                project = excluded.project,
                position = excluded.position
            """,
            (uuid, parent_uuid, project, next_position),
        )

