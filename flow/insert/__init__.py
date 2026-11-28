"""Text insertion backends: how dictated text gets into applications.

Tries methods in order until one succeeds:
1. xdg-desktop-portal RemoteDesktop (type keyboard)
2. Clipboard + notification
3. xclip/wl-copy + notification
"""

from typing import Optional


class Inserter:
    """Base inserter interface."""

    def insert(self, text: str) -> bool:
        """Insert text into the active window.

        Returns:
            True if successful, False if failed or fell back to clipboard.
        """
        raise NotImplementedError

    def copy_to_clipboard(self, text: str) -> bool:
        """Copy text to clipboard (fallback).

        Returns:
            True if successful.
        """
        raise NotImplementedError


def get_inserter() -> Inserter:
    """Get the best available inserter for this desktop environment."""
    # Try portal first (works on Wayland + X11 + locked-down desktops)
    try:
        from flow.insert.portal import PortalInserter
        return PortalInserter()
    except ImportError:
        pass

    # Fallback to clipboard
    try:
        from flow.insert.clipboard import ClipboardInserter
        return ClipboardInserter()
    except ImportError:
        pass

    raise RuntimeError(
        "No text insertion method available. "
        "Install dbus-python for xdg-desktop-portal support."
    )
