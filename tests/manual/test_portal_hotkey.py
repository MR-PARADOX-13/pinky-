"""Manual: does GNOME's GlobalShortcuts portal now offer the right key?

Commit 2df495f disabled the portal because GNOME bound Ctrl+D. The
preferred_trigger was then sent in GTK syntax (<Super><Alt>d); it is now
sent in the spec's format (ALT+LOGO+d). Run this in a GNOME session:

    .venv/bin/python tests/manual/test_portal_hotkey.py

A dialog appears. PASS if it proposes Super+Alt+D (not Ctrl+D) and pressing
it prints "Activated". Then set HOTKEY_ENABLE_PORTAL = True in config.py.
Ctrl+C to quit; quitting closes the session and releases the binding.
"""

from gi.repository import GLib

from flow.hotkeys.portal import PortalHotkeyManager

manager = PortalHotkeyManager()
ok = manager.register("toggle", lambda: print("Activated"))
print("registered:", ok, "| bound trigger reported by the portal:", manager.describe("toggle"))
print("Press the shortcut (Ctrl+C to quit)...")
try:
    GLib.MainLoop().run()
except KeyboardInterrupt:
    manager.unregister("toggle")
