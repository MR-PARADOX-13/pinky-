"""Automatic insertion through xdg-desktop-portal RemoteDesktop.

The portal is the only supported, sandbox-friendly way for a Wayland app
to send input to another app. Typing keysym by keysym breaks on characters
the current keymap lacks (Mutter drops unmapped keysyms), so instead:

1. put the text on the CLIPBOARD *and* PRIMARY selections,
2. send one paste chord (default Shift+Insert) through a portal keyboard,
3. restore the user's previous clipboard text afterwards.

Shift+Insert pastes CLIPBOARD in GTK, Qt, Firefox, Chromium/Electron and
LibreOffice; VTE terminals paste PRIMARY on it, which is why both get the
text. Unicode, newlines and code survive because the target app receives the
exact bytes.

Permission: the first portal session shows a one-time GNOME dialog. That
dialog would steal focus mid-dictation, so insert() never prompts: it only
runs with a saved restore token, which `pinky-flow setup-insert` obtains
ahead of time. Without one, insert() returns False and the caller falls back
to clipboard + notification.
"""

import os
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Callable, Optional

from config import INSERT_PASTE_KEYSYMS, INSERT_RESTORE_CLIPBOARD_DELAY, INSERT_TOKEN_PATH
from flow.insert import Inserter

BUS_NAME = "org.freedesktop.portal.Desktop"
OBJECT_PATH = "/org/freedesktop/portal/desktop"
REMOTE_DESKTOP = "org.freedesktop.portal.RemoteDesktop"
KEYBOARD = 1
PERSIST_UNTIL_REVOKED = 2


class PortalError(RuntimeError):
    pass


class PortalSession:
    """Minimal synchronous RemoteDesktop client on a private D-Bus
    connection and private GLib context, so it can wait for Request
    responses even while the service's main loop is busy transcribing."""

    def __init__(self, timeout: float = 60.0):
        from gi.repository import Gio, GLib

        self._Gio, self._GLib = Gio, GLib
        self._timeout = timeout
        self._context = GLib.MainContext.new()
        self._context.push_thread_default()
        try:
            address = Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION, None)
            self._conn = Gio.DBusConnection.new_for_address_sync(
                address,
                Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
                | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
                None,
                None,
            )
        finally:
            self._context.pop_thread_default()
        self.handle: Optional[str] = None

    def _call(self, method: str, args, interface: str = REMOTE_DESKTOP, path: str = OBJECT_PATH):
        return self._conn.call_sync(
            BUS_NAME, path, interface, method, args, None,
            self._Gio.DBusCallFlags.NONE, int(self._timeout * 1000), None,
        )

    def _request(self, method: str, build_args: Callable[[dict], object]) -> dict:
        """Calls a Request-pattern method and waits for its Response."""
        GLib = self._GLib
        token = f"pinkyflow_{uuid.uuid4().hex}"
        sender = self._conn.get_unique_name()[1:].replace(".", "_")
        request_path = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"
        outcome = {}

        def on_response(_conn, _sender, _path, _iface, _signal, params):
            code, results = params.unpack()
            outcome["code"], outcome["results"] = code, results

        self._context.push_thread_default()
        try:
            sub = self._conn.signal_subscribe(
                BUS_NAME, "org.freedesktop.portal.Request", "Response", request_path,
                None, self._Gio.DBusSignalFlags.NONE,
                on_response,
            )
        finally:
            self._context.pop_thread_default()
        try:
            self._call(method, build_args({"handle_token": GLib.Variant("s", token)}))
            deadline = time.monotonic() + self._timeout
            while "code" not in outcome and time.monotonic() < deadline:
                if not self._context.iteration(False):
                    time.sleep(0.01)
        finally:
            self._conn.signal_unsubscribe(sub)
        if "code" not in outcome:
            raise PortalError(f"{method}: no response within {self._timeout:.0f}s")
        if outcome["code"] != 0:
            raise PortalError(f"{method}: denied or cancelled (code {outcome['code']})")
        return outcome["results"]

    def start(self, restore_token: Optional[str]) -> Optional[str]:
        """CreateSession + SelectDevices(keyboard) + Start. Returns the
        new restore token (the portal issues a fresh one each time)."""
        GLib = self._GLib
        results = self._request(
            "CreateSession",
            lambda opts: GLib.Variant("(a{sv})", ({
                **opts, "session_handle_token": GLib.Variant("s", f"pinkyflow_{uuid.uuid4().hex}"),
            },)),
        )
        self.handle = results["session_handle"]
        select = {
            "types": GLib.Variant("u", KEYBOARD),
            "persist_mode": GLib.Variant("u", PERSIST_UNTIL_REVOKED),
        }
        if restore_token:
            select["restore_token"] = GLib.Variant("s", restore_token)
        self._request("SelectDevices", lambda opts: GLib.Variant("(oa{sv})", (self.handle, {**opts, **select})))
        started = self._request("Start", lambda opts: GLib.Variant("(osa{sv})", (self.handle, "", opts)))
        if not started.get("devices", 0) & KEYBOARD:
            raise PortalError("keyboard access was not granted")
        return started.get("restore_token")

    def press(self, keysyms: list[int]) -> None:
        """Presses keysyms in order, then releases them in reverse (a chord)."""
        GLib = self._GLib
        for keysym, state in [(k, 1) for k in keysyms] + [(k, 0) for k in reversed(keysyms)]:
            self._call(
                "NotifyKeyboardKeysym",
                GLib.Variant("(oa{sv}iu)", (self.handle, {}, keysym, state)),
            )

    def close(self) -> None:
        if self.handle:
            try:
                self._call("Close", None, interface="org.freedesktop.portal.Session", path=self.handle)
            except Exception:
                pass
            self.handle = None
        try:
            self._conn.close_sync(None)
        except Exception:
            pass


def load_token(path: Path = INSERT_TOKEN_PATH) -> Optional[str]:
    try:
        return path.read_text().strip() or None
    except FileNotFoundError:
        return None


def save_token(token: Optional[str], path: Path = INSERT_TOKEN_PATH) -> None:
    if not token:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    # Created 0600 so the token (keyboard access without a dialog) is never briefly world-readable.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w") as handle:
        handle.write(token + "\n")


class PortalInserter(Inserter):
    """Clipboard-assisted paste through the RemoteDesktop portal."""

    def __init__(self, clipboard=None, session_factory=PortalSession, token_path: Path = INSERT_TOKEN_PATH,
                 is_sensitive: Callable[[], bool] = lambda: False):
        from flow.insert.clipboard import ClipboardInserter

        self.clipboard = clipboard or ClipboardInserter()
        self._session_factory = session_factory
        self._token_path = token_path
        self._is_sensitive = is_sensitive
        self.last_failure: Optional[str] = None

    def setup(self) -> bool:
        """Interactive: shows the portal's permission dialog once and
        saves the restore token. Run from `pinky-flow setup-insert`."""
        session = self._session_factory()
        try:
            save_token(session.start(load_token(self._token_path)), self._token_path)
            return True
        finally:
            session.close()

    def insert(self, text: str) -> bool:
        self.last_failure = None
        token = load_token(self._token_path)
        if not token:
            self.last_failure = "automatic typing not set up (run `pinky-flow setup-insert`)"
            return False
        if self._is_sensitive():
            self.last_failure = "focused field looks like a password field"
            return False

        previous = self.clipboard.read_clipboard()
        if not self.clipboard.copy_to_clipboard(text, primary=True):
            self.last_failure = "could not set the clipboard"
            return False

        session = self._session_factory()
        try:
            save_token(session.start(token), self._token_path)
            session.press(list(INSERT_PASTE_KEYSYMS))
            # The target app fetches the clipboard asynchronously after the
            # key event; keep the session and our text in place briefly.
            time.sleep(0.15)
        except Exception as error:
            self.last_failure = f"portal: {error}"
            print(f"[insert] portal paste failed: {error}", file=sys.stderr)
            return False
        finally:
            session.close()

        if previous is not None:
            timer = threading.Timer(INSERT_RESTORE_CLIPBOARD_DELAY, self.clipboard.copy_to_clipboard, (previous,))
            timer.daemon = True
            timer.start()
        return True

    def copy_to_clipboard(self, text: str) -> bool:
        return self.clipboard.copy_to_clipboard(text)
