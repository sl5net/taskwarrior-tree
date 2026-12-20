#!/usr/bin/env python3
"""Entry point for the TaskTree TUI application."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.py.func.ui.task_tree_app import TaskTreeApp


if __name__ == "__main__":
    TaskTreeApp().run()
