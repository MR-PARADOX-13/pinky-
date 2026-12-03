"""Best-effort password-field detection via AT-SPI focus events.

GTK and Qt apps always report focus; Chromium/Electron only when desktop
accessibility is on. If AT-SPI is unavailable, nothing is detected and
insertion behaves as before.
"""

_state = {"password": False, "listener": None}


def start_tracking() -> bool:
    """Registers a focus listener on the default GLib context. Call once
    from a process that runs a GLib main loop (the service)."""
    try:
        import gi

        gi.require_version("Atspi", "2.0")
        from gi.repository import Atspi

        Atspi.init()

        def on_focus(event):
            if event.detail1:
                try:
                    _state["password"] = event.source.get_role() == Atspi.Role.PASSWORD_TEXT
                except Exception:
                    _state["password"] = False

        listener = Atspi.EventListener.new(on_focus)
        listener.register("object:state-changed:focused")
        _state["listener"] = listener
        return True
    except Exception as error:
        print(f"Password-field detection unavailable ({error})")
        return False


def is_password_focused() -> bool:
    return _state["password"]
