"""Preferences → General → Dictation: microphone and language.

Both are stored in settings.json and apply on the next recording.
"""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from flow import settings as settings_store
from flow.languages import LANGUAGES, MEASURED
from flow.models.manager import CATALOG, get_active

DEFAULT_MIC = "System default"


def microphones() -> list:
    """[(stored value, label)]; empty if audio can't be queried."""
    try:
        from flow.audio.capture import list_microphones
        return list_microphones()
    except Exception:  # no PortAudio, no audio server: the default still works
        return []


def language_label(code: str) -> str:
    name = LANGUAGES[code]
    return name if code in MEASURED or code == "auto" else f"{name} (untested)"


def language_warning(code: str, active_model) -> str:
    """Why the chosen language may not work, or "" if nothing to say."""
    if code == "en":
        return "Measured with Pinky Flow."
    entry = CATALOG.get(active_model) if active_model else None
    if entry is None or entry.language == "en":
        return "Needs a multilingual model (Models page): English-only models ignore this setting."
    if code == "auto":
        return "Unreliable on short dictations: choose your language if you know it."
    return ("Not yet tested with Pinky Flow. Speech is written in the language you speak, never "
            "translated. Larger models are more accurate; formatting stays minimal.")


class DictationGroup(Adw.PreferencesGroup):
    def __init__(self, on_toast=None, mics=None):
        super().__init__(title="Dictation", description="Applies on the next recording.")
        self._toast = on_toast or (lambda message: None)
        values = settings_store.load().values
        self._updating = True

        saved = values["input_device"]
        found = microphones() if mics is None else list(mics)
        self._mics = [""] + [value for value, _ in found]
        labels = [DEFAULT_MIC] + [label for _, label in found]
        if saved and saved not in self._mics:
            self._mics.append(saved)  # keep the choice visible while it is unplugged
            labels.append(f"{saved} (not connected)")
        self.microphone = Adw.ComboRow(title="Microphone", model=Gtk.StringList.new(labels),
                                       use_markup=False)
        self.microphone.set_selected(self._mics.index(saved))
        self.microphone.connect("notify::selected", self._on_microphone)
        self.add(self.microphone)

        self._codes = list(LANGUAGES)
        self.language = Adw.ComboRow(
            title="Language",
            model=Gtk.StringList.new([language_label(code) for code in self._codes]),
            use_subtitle=False,
            use_markup=False,
        )
        self.language.set_selected(self._codes.index(values["language"]))
        self.language.connect("notify::selected", self._on_language)
        self.add(self.language)
        self._show_language(values["language"])
        self._updating = False

    def _show_language(self, code: str) -> None:
        self.language.set_subtitle(language_warning(code, get_active()))

    def _save(self, key: str, value) -> bool:
        try:
            settings_store.save({**settings_store.load().values, key: value})
            return True
        except (OSError, ValueError) as error:
            self._toast(f"Could not save settings: {error}")
            return False

    def _on_microphone(self, row, _pspec) -> None:
        if not self._updating:
            self._save("input_device", self._mics[row.get_selected()])

    def _on_language(self, row, _pspec) -> None:
        if self._updating:
            return
        code = self._codes[row.get_selected()]
        if self._save("language", code):
            self._show_language(code)
