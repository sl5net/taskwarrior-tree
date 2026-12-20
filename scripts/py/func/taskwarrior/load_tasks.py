"""Load non-deleted Taskwarrior tasks via JSON export."""

from __future__ import annotations

import json
from typing import Any

from scripts.py.func.taskwarrior.run_task import run_task


def load_tasks() -> tuple[list[dict[str, Any]], str | None]:
    ok, out = run_task(["export"])
    if not ok:
        return [], out
    try:
        data = json.loads(out or "[]")
    except json.JSONDecodeError as exc:
        return [], f"JSON-Fehler bei 'task export': {exc}"
    tasks = [t for t in data if t.get("status") not in ("deleted", "recurring")]
    return tasks, None
