
"""Read ordered child task uuids for a given parent (or top level)."""
from __future__ import annotations

from scripts.py.func.treedb.connect import connect


def get_children(parent_uuid: str | None, project: str = "") -> list[str]:
    # Sibling order is scoped to the parent task when one exists;
    # top-level tasks (no parent) are ordered within their Taskwarrior
    # project instead, matching the previous per-project ordering scheme.
    with connect() as conn:
        if parent_uuid is not None:
            rows = conn.execute(
                "SELECT uuid FROM tree_nodes WHERE parent_uuid = ? ORDER BY position",
                (parent_uuid,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT uuid FROM tree_nodes "
                "WHERE parent_uuid IS NULL AND project = ? ORDER BY position",
                (project,),
            ).fetchall()
    return [row[0] for row in rows]
