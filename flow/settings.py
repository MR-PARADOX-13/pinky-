"""User preferences: ~/.config/pinky/settings.json (docs/CONFIGURATION.md).

- Schema-versioned JSON; every key validated, unknown keys ignored.
- A bad value falls back to its default; an unreadable file is kept as
  settings.json.invalid and defaults are used, so a broken file never stops
  dictation and is never silently destroyed.
- Writes are atomic (temp file in the same directory, fsync, rename), 0600.
- SettingsStore re-reads only when the file changed, so the service applies
  new settings on the next dictation without a restart.
"""

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from flow.languages import LANGUAGES
from config import (
    ENABLE_FILLER_REMOVAL,
    ENABLE_SPOKEN_PUNCTUATION,
    ORIGINAL_TRANSCRIPT_SECONDS,
    SETTINGS_PATH,
    TEXT_MODE,
    WHISPER_LANGUAGE,
)

SCHEMA_VERSION = 1

DEFAULTS = {
    "text_mode": TEXT_MODE,                       # raw | light | smart
    "remove_fillers": ENABLE_FILLER_REMOVAL,      # always on in smart mode
    "spoken_punctuation": ENABLE_SPOKEN_PUNCTUATION,
    "self_corrections": True,                     # smart mode only
    "false_starts": True,                         # smart mode only
    "lists": True,                                # smart mode only
    "protect_terms": True,                        # dictionary words are never edited
    "keep_original": True,                        # in memory, for Paste original
    "original_seconds": ORIGINAL_TRANSCRIPT_SECONDS,
    "paste_original_in_place": False,             # experimental, see INTELLIGENCE_ENGINE.md
    "language": WHISPER_LANGUAGE,                 # flow/languages.py; "auto" = detect
    "input_device": "",                           # "" = system default; else a device name
}

_CHOICES = {"text_mode": ("raw", "light", "smart"), "language": tuple(LANGUAGES)}
_MAX_TEXT = 256  # free-text settings (device names)
_RANGES = {"original_seconds": (10, 600)}


@dataclass(frozen=True)
class Loaded:
    values: dict
    problems: tuple = ()


def validate(data) -> Loaded:
    """Known keys with valid values; everything else becomes its default."""
    if not isinstance(data, dict):
        return Loaded(dict(DEFAULTS), ("settings are not a JSON object",))
    problems = []
    version = data.get("version", SCHEMA_VERSION)
    if version != SCHEMA_VERSION:
        problems.append(f"schema version {version!r}, expected {SCHEMA_VERSION}; reading known keys only")
    values = dict(DEFAULTS)
    for key, value in data.items():
        if key == "version":
            continue
        if key not in DEFAULTS:
            problems.append(f"unknown setting {key!r} ignored")
            continue
        default = DEFAULTS[key]
        if isinstance(default, bool):
            ok = isinstance(value, bool)
        elif isinstance(default, int):
            low, high = _RANGES[key]
            ok = isinstance(value, int) and not isinstance(value, bool) and low <= value <= high
        elif key in _CHOICES:
            ok = value in _CHOICES[key]
        else:
            ok = isinstance(value, str) and len(value) <= _MAX_TEXT and value.isprintable()
        if ok:
            values[key] = value
        else:
            problems.append(f"invalid {key} {value!r}; using {default!r}")
    return Loaded(values, tuple(problems))


def load(path: Path = None) -> Loaded:
    path = Path(path or SETTINGS_PATH)
    try:
        text = path.read_text()
    except FileNotFoundError:
        return Loaded(dict(DEFAULTS))
    except OSError as error:
        return Loaded(dict(DEFAULTS), (f"cannot read {path}: {error}",))
    try:
        data = json.loads(text)
    except ValueError as error:
        backup = path.with_name(path.name + ".invalid")
        try:
            os.replace(path, backup)
            where = f"; kept as {backup}"
        except OSError:
            where = ""
        return Loaded(dict(DEFAULTS), (f"{path} is not valid JSON ({error}){where}",))
    return validate(data)


def save(values: dict, path: Path = None) -> dict:
    """Validates, then writes atomically. Returns what was written.
    Raises ValueError if any value is invalid (nothing is written)."""
    loaded = validate(values)
    bad = [p for p in loaded.problems if not p.startswith("unknown")]
    if bad:
        raise ValueError("; ".join(bad))
    path = Path(path or SETTINGS_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".settings-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as handle:
            json.dump({"version": SCHEMA_VERSION, **loaded.values}, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise
    return loaded.values


class SettingsStore:
    """Cached settings, re-read when the file's mtime/size changes."""

    def __init__(self, path: Path = None):
        self.path = Path(path or SETTINGS_PATH)
        self._stamp = object()
        self._loaded = Loaded(dict(DEFAULTS))

    def _current_stamp(self):
        try:
            stat = self.path.stat()
            return (stat.st_mtime_ns, stat.st_size)
        except OSError:
            return None

    def current(self) -> dict:
        stamp = self._current_stamp()
        if stamp != self._stamp:
            self._loaded = load(self.path)
            for problem in self._loaded.problems:
                print(f"settings: {problem}")
            self._stamp = self._current_stamp()
        return self._loaded.values
