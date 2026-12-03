"""Text insertion backends: how dictated text gets into applications.

Ordered fallback chain: RemoteDesktop portal paste (flow/insert/portal.py)
-> clipboard + notification saying why.
get_inserter() always returns an inserter with clipboard fallback when any
clipboard tool exists.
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
    """Portal paste (when set up) with clipboard+notify as the floor."""
    from flow.insert.clipboard import ClipboardInserter
    from flow.insert.composite import CompositeInserter
    from flow.insert.focus import is_password_focused

    clipboard = ClipboardInserter()
    primary = None
    try:
        from flow.insert.portal import PortalInserter

        primary = PortalInserter(clipboard=clipboard, is_sensitive=is_password_focused)
    except Exception as error:
        print(f"Portal inserter unavailable, using clipboard fallback: {error}")
    return CompositeInserter(primary=primary, fallback=clipboard)
