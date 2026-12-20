"""Tree node metadata container."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class NodeMeta:
    kind: str  # "root" | "project" | "task"
    project: str = ""
    uuid: str | None = None
    task: dict[str, Any] | None = None
