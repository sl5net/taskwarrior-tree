# ---
"""Recursively collect all descendant task uuids below a given task."""
from __future__ import annotations

from scripts.py.func.treedb.connect import connect


def get_descendant_uuids(uuid: str) -> list[str]:
    with connect() as conn:
        rows = conn.execute(
            """
            WITH RECURSIVE descendants (uuid) AS (
                SELECT uuid FROM tree_nodes WHERE parent_uuid = ?
                UNION ALL
                SELECT t.uuid FROM tree_nodes t
                JOIN descendants d ON t.parent_uuid = d.uuid
            )
            SELECT uuid FROM descendants
            """,
            (uuid,),
        ).fetchall()
    return [row[0] for row in rows]

