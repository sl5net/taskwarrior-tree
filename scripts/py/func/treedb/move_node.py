# ---
"""Swap a task with its sibling to move it up or down within its scope."""
from __future__ import annotations

from scripts.py.func.treedb.connect import connect



def move_node(uuid: str, direction: int, active_uuids: set[str] | None = None) -> None:
    # direction: -1 moves the node one step up, +1 one step down, within
    # its current sibling scope (same parent, or same project when the
    # node has no parent). When active_uuids is given, siblings outside
    # that set (e.g. completed tasks) are skipped when looking for the
    # neighbor to swap with, so moving past them has a visible effect.
    with connect() as conn:
        current = conn.execute(
            "SELECT parent_uuid, project, position FROM tree_nodes WHERE uuid = ?",
            (uuid,),
        ).fetchone()
        if current is None:
            return
        parent_uuid, project, position = current
        if parent_uuid is not None:
            scope_filter = "parent_uuid = ?"
            scope_arg = parent_uuid
        else:
            scope_filter = "parent_uuid IS NULL AND project = ?"
            scope_arg = project
        rows = conn.execute(
            f"SELECT uuid, position FROM tree_nodes WHERE {scope_filter} ORDER BY position",
            (scope_arg,),
        ).fetchall()
        if active_uuids is not None:
            rows = [r for r in rows if r[0] == uuid or r[0] in active_uuids]
        siblings = [r[0] for r in rows]
        if uuid not in siblings:
            return
        idx = siblings.index(uuid)
        new_idx = idx + direction
        if new_idx < 0 or new_idx >= len(siblings):
            return
        neighbor_uuid, neighbor_position = rows[new_idx]
        conn.execute(
            "UPDATE tree_nodes SET position = ? WHERE uuid = ?",
            (neighbor_position, uuid),
        )
        conn.execute(
            "UPDATE tree_nodes SET position = ? WHERE uuid = ?",
            (position, neighbor_uuid),
        )
