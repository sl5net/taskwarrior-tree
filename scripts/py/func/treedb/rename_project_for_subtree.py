# ---
"""Propagate a Taskwarrior project change onto a task's SQLite subtree."""
from __future__ import annotations

from scripts.py.func.taskwarrior.run_task import run_task
from scripts.py.func.treedb.connect import connect
from scripts.py.func.treedb.get_descendant_uuids import get_descendant_uuids


def rename_project_for_subtree(uuid: str, new_project: str) -> tuple[bool, str]:
    # Taskwarrior has no concept of the nested children tracked in
    # tree_nodes, so when a task with such children is moved to a
    # different Taskwarrior project, their "project" field must be
    # updated here explicitly. Design decision: every descendant gets
    # the SAME new_project as the moved task (contents move with their
    # container), unlike _rename_project_prefix, which rewrites
    # Taskwarrior's own dot-path project groups by string prefix.
    affected_uuids = [uuid, *get_descendant_uuids(uuid)]
    for affected_uuid in affected_uuids:
        ok, err = run_task([affected_uuid, "modify", f"project:{new_project}"])
        if not ok:
            return False, err
    with connect() as conn:
        conn.executemany(
            "UPDATE tree_nodes SET project = ? WHERE uuid = ?",
            [(new_project, affected_uuid) for affected_uuid in affected_uuids],
        )
    return True, ""

