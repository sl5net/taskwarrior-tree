
#!/usr/bin/env python3
"""Split ./tasktree.py into modular files under ./scripts/py/func."""

from __future__ import annotations

import argparse
import ast
import logging
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_FILE = PROJECT_ROOT / "tasktree.py"
LOG_FILE = PROJECT_ROOT / "log" / "split_tasktree.log"


def configure_logging(dry_run: bool) -> logging.Logger:
    """Configure console logging and optional file logging."""
    logger = logging.getLogger("split_tasktree")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(fmt)
    logger.addHandler(stream_handler)

    if not dry_run:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)

    return logger


def extract_top_level_blocks(source: str) -> dict[str, str]:
    """Extract exact source blocks for top-level functions and classes."""
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    blocks: dict[str, str] = {}

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            dec_lines = [d.lineno for d in getattr(node, "decorator_list", [])]
            start = min([node.lineno, *dec_lines]) - 1
            end = node.end_lineno or node.lineno
            blocks[node.name] = "".join(lines[start:end]).rstrip() + "\n"

    return blocks


def build_target_files(blocks: dict[str, str]) -> dict[Path, str]:
    """Build mapping from target file paths to module contents."""
    required = {
        "NodeMeta",
        "load_order_map",
        "save_order_map",
        "run_task",
        "load_tasks",
        "TaskEditModal",
        "GroupChooseModal",
        "ConfirmModal",
        "TaskTree",
        "TaskTreeApp",
    }
    missing = sorted(required - set(blocks))
    if missing:
        raise ValueError(f"Missing expected definitions in tasktree.py: {', '.join(missing)}")

    func_dir = PROJECT_ROOT / "scripts" / "py" / "func"
    files: dict[Path, str] = {
        PROJECT_ROOT / "scripts" / "__init__.py": "",
        PROJECT_ROOT / "scripts" / "py" / "__init__.py": "",
        func_dir / "__init__.py": "",
        func_dir / "order" / "__init__.py": "",
        func_dir / "taskwarrior" / "__init__.py": "",
        func_dir / "ui" / "__init__.py": "",
        func_dir / "config.py": (
            '"""Shared paths and priority constants for TaskTree."""\n\n'
            "from __future__ import annotations\n\n"
            "import os\n"
            "import shutil\n"
            "from pathlib import Path\n\n"
            'TASK_BIN = shutil.which("task") or os.path.expanduser("~/.local/bin/task")\n'
            'PRIO_ORDER = {"H": 0, "M": 1, "L": 2}\n'
            'CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")) / "task"\n'
            'ORDER_FILE = CONFIG_DIR / "tasktree_order.json"\n'
        ),
        func_dir / "node_meta.py": (
            '"""Tree node metadata container."""\n\n'
            "from __future__ import annotations\n\n"
            "from dataclasses import dataclass\n"
            "from typing import Any\n\n\n"
            + blocks["NodeMeta"]
        ),
        func_dir / "order" / "load_order_map.py": (
            '"""Load persisted manual task ordering per project."""\n\n'
            "from __future__ import annotations\n\n"
            "import json\n\n"
            "from scripts.py.func.config import ORDER_FILE\n\n\n"
            + blocks["load_order_map"]
        ),
        func_dir / "order" / "save_order_map.py": (
            '"""Persist manual task ordering per project."""\n\n'
            "from __future__ import annotations\n\n"
            "import json\n\n"
            "from scripts.py.func.config import CONFIG_DIR, ORDER_FILE\n\n\n"
            + blocks["save_order_map"]
        ),
        func_dir / "taskwarrior" / "run_task.py": (
            '"""Execute Taskwarrior CLI commands safely."""\n\n'
            "from __future__ import annotations\n\n"
            "import subprocess\n\n"
            "from scripts.py.func.config import TASK_BIN\n\n\n"
            + blocks["run_task"]
        ),
        func_dir / "taskwarrior" / "load_tasks.py": (
            '"""Load non-deleted Taskwarrior tasks via JSON export."""\n\n'
            "from __future__ import annotations\n\n"
            "import json\n"
            "from typing import Any\n\n"
            "from scripts.py.func.taskwarrior.run_task import run_task\n\n\n"
            + blocks["load_tasks"]
        ),
        func_dir / "ui" / "task_edit_modal.py": (
            '"""Modal screen for creating and editing a task."""\n\n'
            "from __future__ import annotations\n\n"
            "from typing import Any\n\n"
            "from textual.app import ComposeResult\n"
            "from textual.binding import Binding\n"
            "from textual.containers import Horizontal, Vertical\n"
            "from textual.screen import ModalScreen\n"
            "from textual.widgets import Button, Input, Label, Select\n\n\n"
            + blocks["TaskEditModal"]
        ),
        func_dir / "ui" / "group_choose_modal.py": (
            '"""Modal screen for choosing or creating a target group."""\n\n'
            "from __future__ import annotations\n\n"
            "from textual.app import ComposeResult\n"
            "from textual.binding import Binding\n"
            "from textual.containers import Horizontal, Vertical\n"
            "from textual.events import Key\n"
            "from textual.screen import ModalScreen\n"
            "from textual.widgets import Button, Input, Label, OptionList\n"
            "from textual.widgets.option_list import Option\n\n\n"
            + blocks["GroupChooseModal"]
        ),
        func_dir / "ui" / "confirm_modal.py": (
            '"""Modal confirmation dialog."""\n\n'
            "from __future__ import annotations\n\n"
            "from textual.app import ComposeResult\n"
            "from textual.binding import Binding\n"
            "from textual.containers import Horizontal, Vertical\n"
            "from textual.screen import ModalScreen\n"
            "from textual.widgets import Button, Label\n\n\n"
            + blocks["ConfirmModal"]
        ),
        func_dir / "ui" / "task_tree.py": (
            '"""Tree widget with keyboard navigation bindings."""\n\n'
            "from __future__ import annotations\n\n"
            "from textual.binding import Binding\n"
            "from textual.widgets import Tree\n\n"
            "from scripts.py.func.node_meta import NodeMeta\n\n\n"
            + blocks["TaskTree"]
        ),
        func_dir / "ui" / "task_tree_app.py": (
            '"""Main Textual application for TaskTree."""\n\n'
            "from __future__ import annotations\n\n"
            "from typing import Any\n\n"
            "from rich.text import Text\n"
            "from textual.app import App, ComposeResult\n"
            "from textual.binding import Binding\n"
            "from textual.widgets import Footer, Header, Static\n"
            "from textual.widgets.tree import TreeNode\n\n"
            "from scripts.py.func.config import PRIO_ORDER\n"
            "from scripts.py.func.node_meta import NodeMeta\n"
            "from scripts.py.func.order.load_order_map import load_order_map\n"
            "from scripts.py.func.order.save_order_map import save_order_map\n"
            "from scripts.py.func.taskwarrior.load_tasks import load_tasks\n"
            "from scripts.py.func.taskwarrior.run_task import run_task\n"
            "from scripts.py.func.ui.confirm_modal import ConfirmModal\n"
            "from scripts.py.func.ui.group_choose_modal import GroupChooseModal\n"
            "from scripts.py.func.ui.task_edit_modal import TaskEditModal\n"
            "from scripts.py.func.ui.task_tree import TaskTree\n\n\n"
            + blocks["TaskTreeApp"]
        ),
        SOURCE_FILE: (
            "#!/usr/bin/env python3\n"
            '"""Entry point for the TaskTree TUI application."""\n\n'
            "from __future__ import annotations\n\n"
            "import sys\n"
            "from pathlib import Path\n\n"
            "PROJECT_ROOT = Path(__file__).resolve().parent\n"
            "if str(PROJECT_ROOT) not in sys.path:\n"
            "    sys.path.insert(0, str(PROJECT_ROOT))\n\n"
            "from scripts.py.func.ui.task_tree_app import TaskTreeApp\n\n\n"
            'if __name__ == "__main__":\n'
            "    TaskTreeApp().run()\n"
        ),
    }
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description="Split tasktree.py into ./scripts/py/func.")
    parser.add_argument("--dry-run", action="store_true", help="Simulate without writing files.")
    args = parser.parse_args()

    logger = configure_logging(args.dry_run)
    if not SOURCE_FILE.exists():
        logger.error("Source file not found: %s", SOURCE_FILE)
        return 1

    source = SOURCE_FILE.read_text(encoding="utf-8")
    blocks = extract_top_level_blocks(source)
    targets = build_target_files(blocks)

    for path, content in targets.items():
        rel_path = path.relative_to(PROJECT_ROOT)
        if args.dry_run:
            logger.info("[DRY-RUN] Would write %s (%d bytes)", rel_path, len(content.encode("utf-8")))
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        logger.info("Wrote %s", rel_path)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
