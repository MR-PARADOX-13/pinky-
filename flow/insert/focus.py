"""Best-effort password-field detection via AT-SPI focus events.

GTK and Qt apps always report focus; Chromium/Electron only when desktop
accessibility is on. If AT-SPI is unavailable, nothing is detected and
insertion behaves as before.
"""

_state = {"password": False, "listener": None, "focused": None}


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
                _state["focused"] = event.source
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


def focused():
    """The accessible that has keyboard focus now (None if unknown)."""
    return _state["focused"]


def replace_before_caret(target, expected: str, replacement: str) -> bool:
    """Replaces `expected`, which must sit immediately before the caret of
    `target`, with `replacement` - only if `target` still has focus and is
    not a password field. The replacement is inserted before the old text
    is deleted, so a failure can leave both but never loses either.
    Returns False, touching nothing, whenever anything does not match."""
    if target is None or _state["focused"] is not target or _state["password"]:
        return False
    try:
        text = target.get_text_iface()
        editable = target.get_editable_text_iface()
        if text is None or editable is None:
            return False
        caret = text.get_caret_offset()
        start = caret - len(expected)
        if start < 0 or text.get_text(start, caret) != expected:
            return False
        if not editable.insert_text(caret, replacement, len(replacement)):
            return False
        return bool(editable.delete_text(start, caret))
    except Exception:
        return False
