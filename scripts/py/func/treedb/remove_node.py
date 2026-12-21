
"""Delete a task node and, via cascade, all of its nested descendants."""
from __future__ import annotations

from scripts.py.func.treedb.connect import connect


def remove_node(uuid: str) -> None:
    # ON DELETE CASCADE (see connect.py schema) removes descendants at
    # any depth automatically; no manual recursion needed here.
    with connect() as conn:
        conn.execute("DELETE FROM tree_nodes WHERE uuid = ?", (uuid,))
