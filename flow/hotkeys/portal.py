"""xdg-desktop-portal GlobalShortcuts hotkey registration.

Works on Wayland and X11. Requires user to approve the shortcut once.
"""

import dbus
from gi.repository import GLib
from dbus.mainloop.glib import DBusGMainLoop

from flow.hotkeys import HotkeyManager


class PortalHotkeyManager(HotkeyManager):
    """Register hotkeys using xdg-desktop-portal GlobalShortcuts."""

    PORTAL_BUS_NAME = "org.freedesktop.portal.Desktop"
    PORTAL_OBJECT_PATH = "/org/freedesktop/portal/desktop"
    SHORTCUTS_INTERFACE = "org.freedesktop.portal.GlobalShortcuts"

    def __init__(self):
        DBusGMainLoop(set_as_default=True)
        self.bus = dbus.SessionBus()
        self._callbacks = {}
        self._session_handle = None

        try:
            obj = self.bus.get_object(
                self.PORTAL_BUS_NAME,
                self.PORTAL_OBJECT_PATH,
            )
            self.shortcuts = dbus.Interface(obj, self.SHORTCUTS_INTERFACE)
        except dbus.exceptions.DBusException as e:
            raise ImportError(
                f"xdg-desktop-portal GlobalShortcuts not available: {e}"
            ) from e

    def register(self, action: str, callback) -> bool:
        """Register a hotkey action with the portal.

        Actions like "toggle" are user-facing names. The portal asks the user
        to press a key combination to bind.

        Args:
            action: action name (e.g., "toggle", "start", "stop")
            callback: function() to call when hotkey is pressed

        Returns:
            True if registered.
        """
        try:
            # Create session if needed
            if not self._session_handle:
                self._session_handle = self._create_session()

            # Register action with the portal
            # User will be prompted to set a key binding
            self.shortcuts.BindShortcuts(
                self._session_handle,
                dbus.Array([
                    dbus.String(f"pinky.{action}"),
                ], signature="s"),
                dbus.String(""),  # no shortcuts initially (user will bind)
                dbus.UInt32(0),  # options
            )

            self._callbacks[action] = callback

            # Listen for shortcut activation
            self.bus.add_signal_receiver(
                self._on_shortcut_activated,
                signal_name="Activated",
                bus_name=self.PORTAL_BUS_NAME,
                interface=self.SHORTCUTS_INTERFACE,
            )

            return True
        except Exception as e:
            print(f"Failed to register hotkey {action}: {e}")
            return False

    def unregister(self, action: str) -> bool:
        """Unregister a hotkey action.

        Returns:
            True if unregistered.
        """
        try:
            if self._session_handle:
                self.shortcuts.UnbindShortcuts(
                    self._session_handle,
                    dbus.Array([
                        dbus.String(f"pinky.{action}"),
                    ], signature="s"),
                    dbus.UInt32(0),
                )
            self._callbacks.pop(action, None)
            return True
        except Exception as e:
            print(f"Failed to unregister hotkey {action}: {e}")
            return False

    def _create_session(self) -> str:
        """Create a portal session for shortcuts.

        Returns:
            Session handle path.
        """
        try:
            handle = self.shortcuts.CreateSession(
                dbus.Dictionary({}, signature="sv"),
            )
            return handle
        except Exception as e:
            print(f"Failed to create shortcut session: {e}")
            return None

    def _on_shortcut_activated(self, session_handle: str, action: str, timestamp: int):
        """Portal signal: shortcut was activated."""
        # action is like "pinky.toggle"
        action_name = action.split(".")[-1]

        if action_name in self._callbacks:
            try:
                self._callbacks[action_name]()
            except Exception as e:
                print(f"Hotkey callback error: {e}")
