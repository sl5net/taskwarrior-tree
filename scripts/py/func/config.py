"""Shared paths and priority constants for TaskTree."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

TASK_BIN = shutil.which("task") or os.path.expanduser("~/.local/bin/task")
PRIO_ORDER = {"H": 0, "M": 1, "L": 2}
CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")) / "task"
ORDER_FILE = CONFIG_DIR / "tasktree_order.json"
TREE_DB_FILE = CONFIG_DIR / "tasktree_nodes.sqlite3"
