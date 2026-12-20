"""Load persisted manual task ordering per project."""

from __future__ import annotations

import json

from scripts.py.func.config import ORDER_FILE


def load_order_map() -> dict[str, list[str]]:
    try:
        if ORDER_FILE.exists():
            data = json.loads(ORDER_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return {
                    str(k): [str(u) for u in v]
                    for k, v in data.items()
                    if isinstance(v, list)
                }
    except (OSError, json.JSONDecodeError):
        pass
    return {}
