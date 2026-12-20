"""Execute Taskwarrior CLI commands safely."""

from __future__ import annotations

import subprocess

from scripts.py.func.config import TASK_BIN


def run_task(args: list[str]) -> tuple[bool, str]:
    cmd = [TASK_BIN, "rc.confirmation=no", "rc.bulk=0", *args]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except OSError as exc:
        return False, str(exc)
    if res.returncode != 0:
        err = (res.stderr or res.stdout or f"Exit-Code {res.returncode}").strip()
        return False, err
    return True, res.stdout
