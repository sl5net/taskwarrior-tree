
"""Overwrite sibling positions in bulk to match a given uuid order."""
from __future__ import annotations

from scripts.py.func.treedb.connect import connect


def set_order(ordered_uuids: list[str]) -> None:
    # Each uuid must already have a tree_nodes row (see set_parent); this
    # only rewrites their position values, in the given order, used e.g.
    # by "reset to priority order" (action_reset_sort).
    with connect() as conn:
        conn.executemany(
            "UPDATE tree_nodes SET position = ? WHERE uuid = ?",
            [(i, uuid) for i, uuid in enumerate(ordered_uuids)],
        )
