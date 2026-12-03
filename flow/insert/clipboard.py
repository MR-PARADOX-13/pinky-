"""Clipboard-based text insertion with notification fallback.

Copies text to clipboard and optionally shows a notification.
Works everywhere, doesn't require portal permissions.
Limitation: user must paste manually (Ctrl+V).
"""

import shutil
import subprocess
from typing import Optional

from flow.insert import Inserter

_TEXT_TYPES = {"text/plain;charset=utf-8", "text/plain", "UTF8_STRING", "STRING", "TEXT"}

_COPY = {
    "wl-copy": (["wl-copy"], ["wl-copy", "--primary"]),
    "xclip": (["xclip", "-selection", "clipboard"], ["xclip", "-selection", "primary"]),
    "xsel": (["xsel", "-bi"], ["xsel", "-pi"]),
}
_PASTE = {
    "wl-copy": (["wl-paste", "--list-types"], ["wl-paste", "--no-newline"]),
    "xclip": (["xclip", "-selection", "clipboard", "-o", "-t", "TARGETS"], ["xclip", "-selection", "clipboard", "-o"]),
    "xsel": (None, ["xsel", "-bo"]),
}


class ClipboardInserter(Inserter):
    """Copy to clipboard and notify."""

    def __init__(self):
        self.clipboard_tool = self._find_clipboard_tool()
        if not self.clipboard_tool:
            raise ImportError("No clipboard tool found (xclip/wl-copy/xsel)")

    def insert(self, text: str, reason: Optional[str] = None) -> bool:
        """Copy and tell the user to paste; `reason` says why automatic
        typing didn't happen, when there was an attempt."""
        if self.copy_to_clipboard(text):
            message = "Copied to clipboard - press Ctrl+V to paste"
            self.notify(f"{message}\n({reason})" if reason else message)
            return True
        self.notify("Dictation failed: could not use the clipboard")
        return False

    def copy_to_clipboard(self, text: str, primary: bool = False) -> bool:
        """Copy text to the clipboard (and the PRIMARY selection if asked)."""
        clipboard_cmd, primary_cmd = _COPY[self.clipboard_tool]
        try:
            for cmd in [clipboard_cmd] + ([primary_cmd] if primary else []):
                subprocess.run(cmd, input=text.encode(), check=True, timeout=2)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired) as e:
            print(f"Clipboard copy failed: {e}")
            return False

    def read_clipboard(self) -> Optional[str]:
        """Current clipboard text, or None if it is empty, not plain text
        (e.g. an image, which can't be restored by us), or unreadable."""
        types_cmd, read_cmd = _PASTE[self.clipboard_tool]
        try:
            if types_cmd:
                types = subprocess.run(types_cmd, capture_output=True, timeout=2, text=True).stdout.split()
                if not types or not set(types) & _TEXT_TYPES or any(t.startswith("image/") for t in types):
                    return None
            result = subprocess.run(read_cmd, capture_output=True, timeout=2)
            return result.stdout.decode("utf-8") if result.returncode == 0 and result.stdout else None
        except (subprocess.TimeoutExpired, FileNotFoundError, UnicodeDecodeError):
            return None

    def notify(self, message: str):
        """Desktop notification (best effort)."""
        try:
            subprocess.run(["notify-send", "-u", "low", "-a", "Pinky Flow", "Pinky Flow", message], timeout=2)
        except Exception:
            pass

    @staticmethod
    def _find_clipboard_tool() -> Optional[str]:
        """Find best available clipboard tool."""
        import os

        tools = ["wl-copy", "xclip", "xsel"] if os.environ.get("WAYLAND_DISPLAY") else ["xclip", "xsel", "wl-copy"]
        return next((tool for tool in tools if shutil.which(tool)), None)
