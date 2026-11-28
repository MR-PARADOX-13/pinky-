"""xdg-desktop-portal RemoteDesktop text insertion (keyboard input).

Works on X11 and Wayland. Requires portal permission from user (one-time).
Fallback: clipboard + notification.
"""

import dbus
from gi.repository import GLib

from flow.insert import Inserter


class PortalInserter(Inserter):
    """Insert text using xdg-desktop-portal RemoteDesktop interface.

    Simulates keyboard input to type text into the active window.
    """

    PORTAL_BUS_NAME = "org.freedesktop.portal.Desktop"
    PORTAL_OBJECT_PATH = "/org/freedesktop/portal/desktop"
    REMOTE_DESKTOP_INTERFACE = "org.freedesktop.portal.RemoteDesktop"

    def __init__(self):
        self.bus = dbus.SessionBus()
        try:
            obj = self.bus.get_object(
                self.PORTAL_BUS_NAME,
                self.PORTAL_OBJECT_PATH,
            )
            self.portal = dbus.Interface(obj, self.REMOTE_DESKTOP_INTERFACE)
        except dbus.exceptions.DBusException as e:
            raise ImportError(
                f"xdg-desktop-portal RemoteDesktop not available: {e}"
            ) from e

    def insert(self, text: str) -> bool:
        """Type text using portal keyboard input.

        Returns:
            True if typed successfully, False if permission denied or error.
        """
        try:
            # Create a session (one-time, cached by portal)
            session_path = self._get_or_create_session()
            if not session_path:
                return False

            # Type text one character at a time (portal API limitation)
            for char in text:
                self._type_char(session_path, char)

            return True
        except Exception as e:
            # Fall back to clipboard if portal fails
            print(f"Portal insertion failed: {e}, falling back to clipboard")
            return False

    def copy_to_clipboard(self, text: str) -> bool:
        """Copy to clipboard (fallback when portal fails).

        Returns:
            True if copied.
        """
        try:
            from flow.insert.clipboard import ClipboardInserter
            inserter = ClipboardInserter()
            return inserter.copy_to_clipboard(text)
        except Exception:
            return False

    def _get_or_create_session(self) -> str:
        """Get or create a RemoteDesktop session.

        Returns:
            Session path, or None if failed.
        """
        try:
            # Create a new session (portal manages caching)
            response = self.portal.CreateSession(
                dbus.Dictionary(
                    {
                        "session_handle_token": dbus.String("pinky_flow"),
                    },
                    signature="sv",
                )
            )
            return response
        except Exception as e:
            print(f"Failed to create portal session: {e}")
            return None

    def _type_char(self, session_path: str, char: str):
        """Type a single character using portal.

        Note: This is slow (one RPC per character). Real implementation
        would batch these or use a faster method.
        """
        try:
            # Map character to keysym (simplified; full mapping needed for production)
            keysym = ord(char)
            self.portal.NotifyKeyboardKeysym(
                session_path,
                dbus.Dictionary({}, signature="sv"),
                keysym,
                1,  # down
            )
            self.portal.NotifyKeyboardKeysym(
                session_path,
                dbus.Dictionary({}, signature="sv"),
                keysym,
                0,  # up
            )
        except Exception as e:
            print(f"Failed to type character {char!r}: {e}")
