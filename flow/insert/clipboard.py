"""Clipboard-based text insertion with notification fallback.

Copies text to clipboard and optionally shows a notification.
Works everywhere, doesn't require portal permissions.
Limitation: user must paste manually (Ctrl+V) if paste shortcut isn't bound.
"""

import subprocess
from typing import Optional

from flow.insert import Inserter


class ClipboardInserter(Inserter):
    """Copy to clipboard and notify."""

    def __init__(self):
        # Detect clipboard tool available on system
        self.clipboard_tool = self._find_clipboard_tool()
        if not self.clipboard_tool:
            raise ImportError("No clipboard tool found (xclip/wl-copy/xsel)")

    def insert(self, text: str) -> bool:
        """Copy to clipboard.

        Returns:
            True if copied successfully.
        """
        if self.copy_to_clipboard(text):
            self._notify(f"Copied to clipboard ({len(text)} chars)")
            return True
        return False

    def copy_to_clipboard(self, text: str) -> bool:
        """Copy text to clipboard using best available tool.

        Returns:
            True if successful.
        """
        try:
            if self.clipboard_tool == "wl-copy":
                # Wayland
                subprocess.run(
                    ["wl-copy"],
                    input=text.encode(),
                    check=True,
                    timeout=2,
                )
            elif self.clipboard_tool == "xclip":
                # X11
                subprocess.run(
                    ["xclip", "-selection", "clipboard"],
                    input=text.encode(),
                    check=True,
                    timeout=2,
                )
            elif self.clipboard_tool == "xsel":
                # X11 fallback
                subprocess.run(
                    ["xsel", "-bi"],
                    input=text.encode(),
                    check=True,
                    timeout=2,
                )
            return True
        except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired) as e:
            print(f"Clipboard copy failed: {e}")
            return False

    def _notify(self, message: str):
        """Show desktop notification (best effort)."""
        try:
            subprocess.run(
                ["notify-send", "-u", "low", "Pinky Flow", message],
                timeout=2,
            )
        except Exception:
            # Notification not critical
            pass

    @staticmethod
    def _find_clipboard_tool() -> Optional[str]:
        """Find best available clipboard tool."""
        for tool in ["wl-copy", "xclip", "xsel"]:
            try:
                subprocess.run(
                    ["which", tool],
                    check=True,
                    capture_output=True,
                    timeout=1,
                )
                return tool
            except (subprocess.CalledProcessError, FileNotFoundError):
                pass
        return None
