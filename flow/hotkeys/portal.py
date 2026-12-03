"""xdg-desktop-portal GlobalShortcuts hotkey registration.

Works on Wayland and X11. CreateSession/BindShortcuts are the portal's
two-phase Request pattern: the method call returns a *request* object
path, and the real result arrives later on that path's
org.freedesktop.portal.Request.Response signal (for CreateSession,
results["session_handle"]; for BindShortcuts, results["shortcuts"]).
BindShortcuts' Response may not arrive until the user has clicked
through GNOME's one-time "allow shortcuts" dialog, so _call_request
blocks (via a nested GLib loop - safe because the portal's response is
delivered on this same process's existing GLib main context) with a
generous timeout rather than a short one.
"""

import sys
import time
import uuid
from typing import Optional

import dbus
from gi.repository import GLib
from dbus.mainloop.glib import DBusGMainLoop

from flow.hotkeys import HotkeyManager
from flow.hotkeys.gnome import to_portal_trigger

APP_ID = "io.github.pinky.Flow"


class PortalRequestError(Exception):
    """Raised when a portal Request times out or is denied."""


class PortalHotkeyManager(HotkeyManager):
    """Register hotkeys using xdg-desktop-portal GlobalShortcuts."""

    trigger_name = "portal"

    PORTAL_BUS_NAME = "org.freedesktop.portal.Desktop"
    PORTAL_OBJECT_PATH = "/org/freedesktop/portal/desktop"
    SHORTCUTS_INTERFACE = "org.freedesktop.portal.GlobalShortcuts"
    REQUEST_INTERFACE = "org.freedesktop.portal.Request"
    REGISTRY_INTERFACE = "org.freedesktop.host.portal.Registry"

    # BindShortcuts' Response can wait on the user clicking through a
    # one-time system dialog; CreateSession's is near-instant but shares
    # the same generous budget for simplicity.
    REQUEST_TIMEOUT_SECONDS = 60

    # Shown to the user in the one-time GNOME shortcut-binding dialog.
    ACTION_DESCRIPTIONS = {
        "toggle": "Start/stop dictation",
    }

    def __init__(self):
        DBusGMainLoop(set_as_default=True)
        self.bus = dbus.SessionBus()
        self._callbacks = {}
        self._bound_triggers = {}
        self._session_handle = None

        try:
            obj = self.bus.get_object(self.PORTAL_BUS_NAME, self.PORTAL_OBJECT_PATH)
            self.shortcuts = dbus.Interface(obj, self.SHORTCUTS_INTERFACE)
        except dbus.exceptions.DBusException as e:
            raise ImportError(
                f"xdg-desktop-portal GlobalShortcuts not available: {e}"
            ) from e

        self._register_app_id(obj)

    def _register_app_id(self, desktop_obj) -> None:
        """Best-effort: lets portal dialogs (GlobalShortcuts' binding
        prompt, GNOME Settings' shortcut list) show "Pinky Flow" instead
        of a generic/binary name. Never fatal - a failure here doesn't
        stop shortcuts from working, it just degrades the label."""
        try:
            registry = dbus.Interface(desktop_obj, self.REGISTRY_INTERFACE)
            registry.Register(APP_ID, dbus.Dictionary({}, signature="sv"))
        except Exception as e:
            print(f"App ID registration failed (non-fatal, label only): {e}", file=sys.stderr, flush=True)

    def register(self, action: str, callback) -> bool:
        """Register a hotkey action with the portal.

        The portal prompts the user once to approve or customize the
        binding. Returns True once BindShortcuts' Response reports
        success, False on denial/timeout/error.
        """
        try:
            if not self._session_handle:
                self._session_handle = self._create_session()

            description = self.ACTION_DESCRIPTIONS.get(action, action)
            from config import HOTKEY_DEFAULT_TRIGGER

            shortcut_props = dbus.Dictionary(
                {
                    "description": dbus.String(description),
                    # Spec format (LOGO+ALT+d), not GTK's <Super><Alt>d: GNOME
                    # mis-parsed the GTK form and offered Ctrl+D instead.
                    "preferred_trigger": dbus.String(to_portal_trigger(HOTKEY_DEFAULT_TRIGGER)),
                },
                signature="sv",
            )
            shortcuts_arg = dbus.Array(
                [(dbus.String(f"pinky.{action}"), shortcut_props)],
                signature="(sa{sv})",
            )

            code, results = self._call_request(
                self.shortcuts.BindShortcuts,
                self._session_handle,
                shortcuts_arg,
                "",
                options={},
            )
            if code != 0:
                print(f"Hotkey binding for {action!r} was declined (code {code})", file=sys.stderr, flush=True)
                return False

            self._callbacks[action] = callback
            for shortcut_id, props in results.get("shortcuts", []):
                if shortcut_id == f"pinky.{action}":
                    trigger = props.get("trigger_description") or props.get("preferred_trigger")
                    self._bound_triggers[action] = str(trigger) if trigger else None

            self.bus.add_signal_receiver(
                self._on_shortcut_activated,
                signal_name="Activated",
                bus_name=self.PORTAL_BUS_NAME,
                dbus_interface=self.SHORTCUTS_INTERFACE,
            )

            return True
        except PortalRequestError as e:
            print(f"Failed to register hotkey {action}: {e}", file=sys.stderr, flush=True)
            return False
        except Exception as e:
            print(f"Failed to register hotkey {action}: {e}", file=sys.stderr, flush=True)
            return False

    def unregister(self, action: str) -> bool:
        try:
            if self._session_handle:
                self.shortcuts.UnbindShortcuts(
                    self._session_handle,
                    dbus.Array([dbus.String(f"pinky.{action}")], signature="s"),
                    dbus.UInt32(0),
                )
            self._callbacks.pop(action, None)
            self._bound_triggers.pop(action, None)
            return True
        except Exception as e:
            print(f"Failed to unregister hotkey {action}: {e}", file=sys.stderr, flush=True)
            return False

    def describe(self, action: str) -> Optional[str]:
        """Human-readable bound trigger for `pinky-flow diagnose`, or
        None if not yet known (e.g. binding dialog still pending)."""
        return self._bound_triggers.get(action)

    def _create_session(self) -> str:
        # session_handle_token is required, not optional: confirmed live
        # that the system xdg-desktop-portal (not just GNOME's backend)
        # hits `assertion failed: (session->token != NULL)` and aborts
        # the whole portal daemon without it - handle_token alone (added
        # by _call_request) isn't enough, this is a second, separate
        # token for the resulting Session object.
        code, results = self._call_request(
            self.shortcuts.CreateSession,
            options={"session_handle_token": f"pinkyflow_session_{uuid.uuid4().hex}"},
        )
        if code != 0 or "session_handle" not in results:
            raise PortalRequestError(f"CreateSession failed (response code {code})")
        return str(results["session_handle"])

    def _call_request(self, method, *args, options: dict):
        """Calls a portal Request-pattern method and blocks (nested
        GLib loop on the already-running default context) until its
        Response signal arrives or REQUEST_TIMEOUT_SECONDS elapses.

        Uses the predictable request path (handle_token + our own
        unique bus name) so the Response signal match is in place
        before the method call can possibly complete, closing the race
        a "call then subscribe" sequence would have.
        """
        token = f"pinkyflow_{uuid.uuid4().hex}"
        full_options = dict(options)
        full_options["handle_token"] = token

        sender = self.bus.get_unique_name()[1:].replace(".", "_")
        request_path = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"

        outcome = {}
        loop = GLib.MainLoop()

        def on_response(response_code, results):
            outcome["code"] = int(response_code)
            outcome["results"] = {str(k): v for k, v in dict(results).items()}
            loop.quit()

        match = self.bus.add_signal_receiver(
            on_response,
            signal_name="Response",
            dbus_interface=self.REQUEST_INTERFACE,
            path=request_path,
        )

        try:
            method(*args, dbus.Dictionary(full_options, signature="sv"))
        except Exception:
            match.remove()
            raise

        timeout_id = GLib.timeout_add_seconds(self.REQUEST_TIMEOUT_SECONDS, loop.quit)
        loop.run()
        GLib.source_remove(timeout_id)
        match.remove()

        if "code" not in outcome:
            raise PortalRequestError(f"timed out waiting for Response on {request_path}")
        return outcome["code"], outcome["results"]

    def _on_shortcut_activated(self, session_handle: str, shortcut_id: str, timestamp: int, options):
        """Portal signal: shortcut was pressed. Filters to our own
        session (other apps' GlobalShortcuts sessions fire on the same
        bus-wide signal) and ignores anything but our own actions."""
        if str(session_handle) != self._session_handle:
            return

        action_name = str(shortcut_id).split(".")[-1]
        callback = self._callbacks.get(action_name)
        if callback:
            try:
                callback()
            except Exception as e:
                print(f"Hotkey callback error: {e}", file=sys.stderr, flush=True)
