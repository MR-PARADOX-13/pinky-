"""GNOME custom shortcut for `Toggle`, with conflict detection.

The same gsettings custom keybinding scripts/flow/install-hotkey-fallback.sh
writes, done from Python so the packaged app (no shell scripts) can set it up
too. It calls the service over D-Bus with gdbus, so pressing the key starts no
Python process.
"""

import re
from typing import Optional

MEDIA_KEYS = "org.gnome.settings-daemon.plugins.media-keys"
CUSTOM_SCHEMA = MEDIA_KEYS + ".custom-keybinding"
SLOT_PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/pinky-flow-toggle/"
TOGGLE_COMMAND = (
    "gdbus call --session --dest io.github.pinky.Flow --object-path /io/github/pinky/Flow "
    "--method io.github.pinky.Flow.Toggle"
)
BUILTIN_SCHEMAS = (
    "org.gnome.desktop.wm.keybindings",
    "org.gnome.shell.keybindings",
    "org.gnome.mutter.keybindings",
    "org.gnome.mutter.wayland.keybindings",
    MEDIA_KEYS,
)
_ALIASES = {"primary": "ctrl", "control": "ctrl", "mod4": "super", "mod1": "alt", "logo": "super"}
_PORTAL_NAMES = {"ctrl": "CTRL", "alt": "ALT", "shift": "SHIFT", "super": "LOGO"}


def parse(accel: str) -> Optional[tuple[frozenset, str]]:
    """'<Super><Alt>d' -> ({'super', 'alt'}, 'd'); None for empty/disabled."""
    mods = re.findall(r"<([^>]+)>", accel)
    key = re.sub(r"<[^>]+>", "", accel).strip()
    if not key:
        return None
    return frozenset(_ALIASES.get(m.lower(), m.lower()) for m in mods), key.lower()


def to_portal_trigger(accel: str) -> str:
    """GTK accelerator -> XDG shortcuts-spec trigger ('<Super><Alt>d' -> 'LOGO+ALT+d').
    The GlobalShortcuts portal expects the latter in preferred_trigger."""
    mods, key = parse(accel)
    order = ["ctrl", "alt", "shift", "super"]
    return "+".join([_PORTAL_NAMES[m] for m in order if m in mods] + [key])


def _settings(schema: str, path: Optional[str] = None):
    from gi.repository import Gio

    source = Gio.SettingsSchemaSource.get_default()
    if source is None or source.lookup(schema, True) is None:
        return None
    return Gio.Settings.new_with_path(schema, path) if path else Gio.Settings.new(schema)


def find_conflicts(accel: str) -> list[str]:
    """Existing GNOME bindings (built-in and custom, other than ours) that use `accel`."""
    wanted = parse(accel)
    conflicts = []
    for schema in BUILTIN_SCHEMAS:
        settings = _settings(schema)
        if settings is None:
            continue
        for key in settings.props.settings_schema.list_keys():
            value = settings.get_value(key).unpack()
            values = value if isinstance(value, list) else [value] if isinstance(value, str) else []
            if any(isinstance(v, str) and parse(v) == wanted for v in values):
                conflicts.append(f"{schema} {key}")
    media = _settings(MEDIA_KEYS)
    for path in media.get_strv("custom-keybindings") if media else []:
        if path == SLOT_PATH:
            continue
        custom = _settings(CUSTOM_SCHEMA, path)
        if custom and parse(custom.get_string("binding")) == wanted:
            conflicts.append(f"custom shortcut {custom.get_string('name')!r}")
    return conflicts


def install(accel: str) -> None:
    """Adds (or updates) the Pinky Flow custom shortcut; never touches others."""
    media = _settings(MEDIA_KEYS)
    if media is None:
        raise RuntimeError("GNOME media-keys settings not found (not a GNOME session?)")
    paths = media.get_strv("custom-keybindings")
    if SLOT_PATH not in paths:
        media.set_strv("custom-keybindings", paths + [SLOT_PATH])
    slot = _settings(CUSTOM_SCHEMA, SLOT_PATH)
    slot.set_string("name", "Pinky Flow Toggle")
    slot.set_string("command", TOGGLE_COMMAND)
    slot.set_string("binding", accel)
    from gi.repository import Gio

    Gio.Settings.sync()


def installed_binding() -> Optional[str]:
    media = _settings(MEDIA_KEYS)
    if media is None or SLOT_PATH not in media.get_strv("custom-keybindings"):
        return None
    return _settings(CUSTOM_SCHEMA, SLOT_PATH).get_string("binding") or None
