
"""Look up a single task's registered parent and project, if any."""
from __future__ import annotations

from scripts.py.func.treedb.connect import connect


def get_node(uuid: str) -> tuple[str | None, str] | None:
    # Returns (parent_uuid, project) if this uuid already has a tree_nodes
    # row (anywhere in the tree, not only at top level), or None if it has
    # never been registered yet. Used to tell "new task, not yet tracked"
    # apart from "existing nested child, correctly absent from the
    # top-level listing for its project".
    with connect() as conn:
        row = conn.execute(
            "SELECT parent_uuid, project FROM tree_nodes WHERE uuid = ?",
            (uuid,),
        ).fetchone()
    return (row[0], row[1]) if row is not None else None
