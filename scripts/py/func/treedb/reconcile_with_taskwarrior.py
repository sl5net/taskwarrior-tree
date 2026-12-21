
"""Drop tree_nodes rows whose task no longer exists in Taskwarrior."""
from __future__ import annotations

from scripts.py.func.treedb.connect import connect


def reconcile_with_taskwarrior(existing_uuids: set[str]) -> None:
    # Taskwarrior deletions (e.g. "task delete"/"task purge" run outside
    # this app) are invisible to this database until this runs. Intended
    # to be called on every tree reload. Cascading deletes (see
    # remove_node) take care of any now-orphaned descendants.
    with connect() as conn:
        rows = conn.execute("SELECT uuid FROM tree_nodes").fetchall()
        stale_uuids = [row[0] for row in rows if row[0] not in existing_uuids]
        for stale_uuid in stale_uuids:
            conn.execute("DELETE FROM tree_nodes WHERE uuid = ?", (stale_uuid,))
