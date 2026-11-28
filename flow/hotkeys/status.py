"""Persisted record of the hotkey trigger the running service actually
registered, so `pinky-flow diagnose` - a separate process that works
without D-Bus or a live service (see flow/stt/diagnose.py) - can report
real state instead of just capability.
"""

import json
import time
from pathlib import Path
from typing import Optional

from config import HOTKEY_STATUS_PATH


def write_status(trigger: str, bound_key: Optional[str], path: Optional[Path] = None) -> None:
    """trigger: "portal" | "cli_fallback" | "none"."""
    path = path or HOTKEY_STATUS_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "trigger": trigger,
        "bound_key": bound_key,
        "updated_at": time.time(),
    }))


def read_status(path: Optional[Path] = None) -> Optional[dict]:
    path = path or HOTKEY_STATUS_PATH
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None
