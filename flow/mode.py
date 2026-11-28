"""Output mode: how a completed transcript is delivered.

clipboard (default): copied to the clipboard automatically; the
    indicator's pop-up says "Text copied to clipboard".
review: nothing is copied or typed automatically. The transcript rides
    on the existing TranscriptReady D-Bus signal; the GNOME Shell
    indicator shows it in a review bubble with its own Copy button.
"""

from pathlib import Path
from typing import Optional

from config import OUTPUT_MODE_PATH, DEFAULT_OUTPUT_MODE

VALID_MODES = ("clipboard", "review")


def load_mode(path: Optional[Path] = None) -> str:
    """Returns the saved mode, or the default if none was ever saved."""
    path = path or OUTPUT_MODE_PATH
    try:
        mode = path.read_text().strip()
        if mode in VALID_MODES:
            return mode
    except FileNotFoundError:
        pass
    return DEFAULT_OUTPUT_MODE


def save_mode(mode: str, path: Optional[Path] = None) -> None:
    """Persists mode. Raises ValueError for anything outside VALID_MODES."""
    if mode not in VALID_MODES:
        raise ValueError(f"Unknown mode {mode!r}, must be one of {VALID_MODES}")
    path = path or OUTPUT_MODE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(mode + "\n")
