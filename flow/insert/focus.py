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


def replace_before_caret(target, expected: str, replacement: str) -> str:
    """Replaces `expected`, sitting immediately before the caret of `target`,
    with `replacement`. Returns:

    - "replaced": done and verified;
    - "untouched": refused or rolled back; the field is as it was;
    - "partial": the field changed but could not be verified - the caller
      must tell the user to check it.

    Refuses unless `target` still has focus, is not a password field, and
    `expected` occurs exactly once in the field, ending at the caret.
    AT-SPI offers no transaction: the steps below are re-verified, but text
    typed between two of them can still interleave, which is why the caller
    keeps this off by default (settings: paste_original_in_place).
    """
    if target is None or _state["focused"] is not target or _state["password"]:
        return "untouched"
    try:
        text = target.get_text_iface()
        editable = target.get_editable_text_iface()
        if text is None or editable is None:
            return "untouched"
        whole = text.get_text(0, text.get_character_count())
        caret = text.get_caret_offset()
        start = caret - len(expected)
        if start < 0 or whole.count(expected) != 1 or whole[start:caret] != expected:
            return "untouched"
        if not editable.insert_text(caret, replacement, len(replacement)):
            return "untouched"
        inserted = text.get_text(caret, caret + len(replacement)) == replacement
        if not inserted or text.get_text(start, caret) != expected:
            # Something moved under us: undo our insert if it is where we put it.
            if inserted and editable.delete_text(caret, caret + len(replacement)):
                return "untouched"
            return "partial"
        if not editable.delete_text(start, caret):
            return "partial"
        return "replaced" if text.get_text(start, start + len(replacement)) == replacement else "partial"
    except Exception:
        return "partial"
