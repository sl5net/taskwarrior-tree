"""Persist manual task ordering per project."""

from __future__ import annotations

import json

from scripts.py.func.config import CONFIG_DIR, ORDER_FILE


def save_order_map(order_map: dict[str, list[str]]) -> None:
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        ORDER_FILE.write_text(json.dumps(order_map, indent=2), encoding="utf-8")
    except OSError:
        pass
