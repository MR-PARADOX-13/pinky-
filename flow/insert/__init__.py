"""Text insertion backends: how dictated text gets into applications.

Ordered fallback chain (Phase 6): portal RemoteDesktop -> clipboard+notify.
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
    """Best available inserter. Portal is tried for direct insertion;
    clipboard is always the guaranteed fallback floor when available."""
    from flow.insert.clipboard import ClipboardInserter
    from flow.insert.composite import CompositeInserter

    clipboard = ClipboardInserter()
    primary = None
    try:
        from flow.insert.portal import PortalInserter

        primary = PortalInserter()
    except Exception as error:
        print(f"Portal inserter unavailable, using clipboard fallback: {error}")
    return CompositeInserter(primary=primary, fallback=clipboard)
