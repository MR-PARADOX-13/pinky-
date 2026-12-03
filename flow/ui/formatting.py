"""Preferences: Formatting page and the Original transcript group.

Every switch writes ~/.config/pinky/settings.json at once (flow/settings.py);
the service applies it on the next dictation. The preview runs the real
Intelligence Engine with the same settings, vocabulary and replacements the
service uses.
"""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

from config import FUZZY_MATCH_THRESHOLD, REPLACEMENTS_PATH, VOCABULARY_PATH, WHISPER_LANGUAGE
from flow import settings as settings_store
from flow.replacements import load_replacements
from flow.text.engine import MODES, TextEngine
from flow.vocabulary import load_vocabulary_list

MODE_TITLES = {
    "raw": ("Raw", "Exactly what was heard, nothing changed."),
    "light": ("Light", "Spacing, a capital letter and a full stop. Never rewrites your words."),
    "smart": ("Smart", "Light, plus filler removal and the spoken edits you switch on below."),
}

CLEANUP = [
    ("remove_fillers", "Remove filler words",
     "Drops “um”, “uh” and “erm”. Always on in Smart mode."),
    ("spoken_punctuation", "Spoken punctuation",
     "Say “comma”, “period”, “question mark”, “new line”. Smart mode adds “new paragraph”, "
     "“colon”, and keeps the word when you mean the word (“the comma”)."),
    ("protect_terms", "Protect dictionary words",
     "Words in your vocabulary file are never removed or changed by cleanup."),
]

SMART = [
    ("self_corrections", "Self-corrections",
     "“at 2 actually 3” → “at 3”. Also weekdays, dates, names after “I mean”, and "
     "“… Scratch that.” Only when the correction is explicit."),
    ("false_starts", "False starts",
     "“I think we I think we should” → “I think we should”. Repeated numbers and “not” are kept."),
    ("lists", "Lists",
     "“first, … second, …”, “number one … number two …” or “bullet point …” become a list."),
]

SAMPLE = "um so my goals are, first, finish the report at 2 actually 3, second, call Mary I mean Anna"

_RULE_NAMES = {
    "filler.remove": "filler removed",
    "backtrack.correction": "correction applied",
    "command.scratch_that": "“scratch that” applied",
    "false_start.repeat": "false start removed",
    "repeat.collapse": "repeated word removed",
    "list.marker": "list formatted",
    "punctuation.spoken": "punctuation inserted",
    "replacement.user": "replacement",
    "vocabulary.fuzzy": "vocabulary correction",
}


def describe(result) -> str:
    """One line listing what the engine changed, for people."""
    counts = {}
    for edit in result.edits:
        name = _RULE_NAMES.get(edit.rule)
        if name:
            counts[name] = counts.get(name, 0) + 1
    if not counts:
        return "No word changes."
    return "Changes: " + ", ".join(f"{n} × {k}" if n > 1 else k for k, n in counts.items()) + "."


class FormattingPage(Adw.PreferencesPage):
    def __init__(self, on_toast=None):
        super().__init__(title="Formatting", icon_name="format-justify-left-symbolic")
        self._toast = on_toast or (lambda message: None)
        self._values = settings_store.load().values
        self._vocabulary = load_vocabulary_list(VOCABULARY_PATH)
        self._replacements = load_replacements(REPLACEMENTS_PATH)
        self._switches = {}
        self._updating = False

        mode_group = Adw.PreferencesGroup(
            title="Formatting",
            description="How Pinky tidies what you say before delivering it. Applies to your next dictation.",
        )
        self._mode_row = Adw.ComboRow(
            title="Mode",
            model=Gtk.StringList.new([MODE_TITLES[m][0] for m in MODES]),
        )
        self._mode_row.connect("notify::selected", self._on_mode)
        mode_group.add(self._mode_row)
        self.add(mode_group)

        cleanup = Adw.PreferencesGroup(title="Cleanup")
        for key, title, subtitle in CLEANUP:
            cleanup.add(self._switch(key, title, subtitle))
        self.add(cleanup)

        self._smart_group = Adw.PreferencesGroup(
            title="Smart mode", description="Spoken edits. Ignored in Raw and Light.",
        )
        for key, title, subtitle in SMART:
            self._smart_group.add(self._switch(key, title, subtitle))
        self.add(self._smart_group)

        preview = Adw.PreferencesGroup(
            title="Preview",
            description="Type what you might say. This runs the real formatter with the settings above.",
        )
        self._input = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False,
                                   top_margin=10, bottom_margin=10, left_margin=12, right_margin=12)
        self._input.get_buffer().set_text(SAMPLE)
        self._input.get_buffer().connect("changed", lambda *_: self.refresh_preview())
        self._input.update_property([Gtk.AccessibleProperty.LABEL], ["Preview input"])
        frame = Gtk.Frame(child=self._input, margin_bottom=8)
        frame.add_css_class("pinky-preview-input")
        preview.add(frame)
        self.output = Gtk.Label(xalign=0, wrap=True, selectable=True, margin_top=10, margin_bottom=10,
                                margin_start=12, margin_end=12)
        self.output.update_property([Gtk.AccessibleProperty.LABEL], ["Preview output"])
        output_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        output_box.add_css_class("card")
        output_box.add_css_class("pinky-preview-output")
        output_box.append(self.output)
        preview.add(output_box)
        self.changes = Gtk.Label(xalign=0, wrap=True, margin_top=6)
        self.changes.add_css_class("dim-label")
        self.changes.add_css_class("caption")
        preview.add(self.changes)
        self.add(preview)

        reset = Adw.PreferencesGroup()
        reset_row = Adw.ButtonRow(title="Restore defaults")
        reset_row.connect("activated", self._on_reset)
        reset.add(reset_row)
        self.add(reset)

        self._show(self._values)

    def _switch(self, key, title, subtitle) -> Adw.SwitchRow:
        row = Adw.SwitchRow(title=title, subtitle=subtitle)
        row.connect("notify::active", self._on_switch, key)
        self._switches[key] = row
        return row

    # ---- state ------------------------------------------------------------

    def _show(self, values: dict) -> None:
        self._updating = True
        self._values = dict(values)
        self._mode_row.set_selected(MODES.index(values["text_mode"]))
        self._mode_row.set_subtitle(MODE_TITLES[values["text_mode"]][1])
        smart = values["text_mode"] == "smart"
        for key, row in self._switches.items():
            row.set_active(True if key == "remove_fillers" and smart else values[key])
        self._switches["remove_fillers"].set_sensitive(not smart and values["text_mode"] != "raw")
        self._switches["spoken_punctuation"].set_sensitive(values["text_mode"] != "raw")
        self._switches["protect_terms"].set_sensitive(values["text_mode"] != "raw")
        self._smart_group.set_sensitive(smart)
        self._updating = False
        self.refresh_preview()

    def _save(self, changes: dict) -> None:
        # Re-read first so settings changed elsewhere (Privacy page) survive.
        try:
            self._values = settings_store.save({**settings_store.load().values, **changes})
        except (OSError, ValueError) as error:
            self._toast(f"Could not save settings: {error}")
        self._show(self._values)

    def _on_mode(self, row, _pspec) -> None:
        if not self._updating:
            self._save({"text_mode": MODES[row.get_selected()]})

    def _on_switch(self, row, _pspec, key) -> None:
        if self._updating:
            return
        if key == "remove_fillers" and self._values["text_mode"] == "smart":
            return  # shown on and locked in smart mode; the stored choice is for light
        self._save({key: row.get_active()})

    def _on_reset(self, _row) -> None:
        keys = ["text_mode"] + [key for key, _, _ in CLEANUP + SMART]
        self._save({key: settings_store.DEFAULTS[key] for key in keys})
        self._toast("Formatting settings restored to defaults")

    def refresh_preview(self) -> None:
        buffer = self._input.get_buffer()
        text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)
        engine = TextEngine.from_settings(
            self._values,
            replacements=self._replacements,
            vocabulary=self._vocabulary,
            fuzzy_threshold=FUZZY_MATCH_THRESHOLD,
            language=WHISPER_LANGUAGE,
        )
        result = engine.process(text)
        self.output.set_label(result.final or "—")
        self.changes.set_label(describe(result))

    def set_input(self, text: str) -> None:
        self._input.get_buffer().set_text(text)


class OriginalTranscriptGroup(Adw.PreferencesGroup):
    """Privacy page: keeping the last transcript for Paste original."""

    OUTCOMES = {
        "clipboard": "Original transcript copied to the clipboard",
        "replaced": "Replaced the last dictation with the original",
        "partial": "Original copied — the text field changed while replacing, please check it",
        "unchanged": "Formatting did not change the last dictation",
        "unavailable": "No recent dictation to restore",
    }

    def __init__(self, on_toast=None):
        super().__init__(
            title="Original transcript",
            description="Kept in memory only, never written to disk, and dropped when you start a new dictation.",
        )
        self._toast = on_toast or (lambda message: None)
        self._values = settings_store.load().values
        self._updating = True

        self.keep = Adw.SwitchRow(
            title="Keep the last transcript",
            subtitle="Lets you get back exactly what you said, before formatting.",
            active=self._values["keep_original"],
        )
        self.keep.connect("notify::active", lambda row, _: self._set("keep_original", row.get_active()))
        self.add(self.keep)

        self.seconds = Adw.SpinRow.new_with_range(10, 600, 10)
        self.seconds.set_title("Forget after (seconds)")
        self.seconds.set_value(self._values["original_seconds"])
        self.seconds.connect("notify::value", lambda row, _: self._set("original_seconds", int(row.get_value())))
        self.add(self.seconds)

        self.in_place = Adw.SwitchRow(
            title="Replace typed text in place (experimental)",
            subtitle="Only when the same field still has focus and the text is unchanged; "
                     "otherwise the original is copied. Not yet tested in every app.",
            active=self._values["paste_original_in_place"],
        )
        self.in_place.connect("notify::active",
                              lambda row, _: self._set("paste_original_in_place", row.get_active()))
        self.add(self.in_place)

        paste = Adw.ButtonRow(title="Copy original of last dictation")
        paste.connect("activated", self._on_paste)
        self.add(paste)
        self._sync()
        self._updating = False

    def _sync(self) -> None:
        self.seconds.set_sensitive(self._values["keep_original"])
        self.in_place.set_sensitive(self._values["keep_original"])

    def _set(self, key, value) -> None:
        if self._updating:
            return
        # Re-read so a change made on the Formatting page is not overwritten.
        values = {**settings_store.load().values, key: value}
        try:
            self._values = settings_store.save(values)
        except (OSError, ValueError) as error:
            self._toast(f"Could not save settings: {error}")
        self._sync()

    def _on_paste(self, _row) -> None:
        try:
            from flow.cli import FlowClient

            outcome = str(FlowClient().service.PasteOriginal())
        except Exception:
            outcome = None
        self._toast(self.OUTCOMES.get(outcome, "Pinky Flow service is not running"))
