"""Preferences dialog: hotkey status, vocabulary/replacement files, and a
privacy page listing what is and isn't stored (docs/PINKY_FLOW_ARCHITECTURE.md §7).
"""

import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk

from config import REPLACEMENTS_PATH, SNIPPETS_PATH, VOCABULARY_PATH
from flow.hotkeys.status import read_status
from flow.ui.dictation import DictationGroup
from flow.ui.formatting import FormattingPage, OriginalTranscriptGroup
from flow.models.manager import (
    CATALOG,
    IncompleteDownloadError,
    delete,
    download,
    get_active,
    is_downloaded,
    set_active,
)


SNIPPETS_TEMPLATE = """# Snippets: say the trigger on its own, get the text.
# One per line: trigger => text     (\\n = line break)
# Fires only when the whole dictation is the trigger.
# my address => 12 Example Road\\nYour City
"""


class FlowPreferences(Adw.PreferencesDialog):
    def __init__(self):
        super().__init__()
        self.set_title("Preferences")
        self.formatting = FormattingPage(on_toast=self._toast)
        self.add(self.formatting)
        self.add(self._general_page())
        self._models_group = None
        self._model_rows = {}
        self.add(self._models_page())
        self.privacy_page = self._privacy_page()
        self.add(self.privacy_page)

    def _general_page(self) -> Adw.PreferencesPage:
        page = Adw.PreferencesPage(title="General", icon_name="preferences-system-symbolic")
        self.dictation = DictationGroup(on_toast=self._toast)
        page.add(self.dictation)

        hotkey_group = Adw.PreferencesGroup(title="Hotkey")
        status = read_status()
        bound_key = status.get("bound_key") if status else None
        hotkey_group.add(Adw.ActionRow(
            title="Global shortcut",
            subtitle=bound_key or "Not bound — see scripts/flow/install-hotkey-fallback.sh",
        ))
        page.add(hotkey_group)

        files_group = Adw.PreferencesGroup(
            title="Custom words",
            description="Plain text files, one entry per line. Changes apply on the next recording.",
        )
        files_group.add(self._file_row("Vocabulary", VOCABULARY_PATH))
        files_group.add(self._file_row("Replacements", REPLACEMENTS_PATH))
        files_group.add(self._file_row("Snippets", SNIPPETS_PATH, template=SNIPPETS_TEMPLATE))
        page.add(files_group)

        return page

    def _file_row(self, title: str, path, template: str = "") -> Adw.ActionRow:
        row = Adw.ActionRow(title=title, subtitle=str(path), use_markup=False)
        button = Gtk.Button(icon_name="document-open-symbolic", tooltip_text=f"Open {title.lower()}")
        button.set_valign(Gtk.Align.CENTER)
        button.connect("clicked", lambda _b: self._open_file(path, template))
        row.add_suffix(button)
        return row

    @staticmethod
    def _open_file(path, template: str = "") -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_text(template)
        Gio.AppInfo.launch_default_for_uri(path.as_uri(), None)

    def _models_page(self) -> Adw.PreferencesPage:
        page = Adw.PreferencesPage(title="Models", icon_name="folder-download-symbolic")
        self._models_group = Adw.PreferencesGroup(
            title="STT models",
            description="Downloaded only when you ask - approximate sizes shown below "
                        "(docs/PINKY_FLOW_ARCHITECTURE.md §7).",
        )
        page.add(self._models_group)
        self._refresh_models_group()
        return page

    def _refresh_models_group(self) -> None:
        group = self._models_group
        # Adw.PreferencesGroup has no "clear": drop each row we added before.
        for row in self._model_rows.values():
            group.remove(row)
        self._model_rows = {}

        active = get_active()
        for name, entry in CATALOG.items():
            row = self._build_model_row(name, entry, active == name)
            self._model_rows[name] = row
            group.add(row)

    def _build_model_row(self, name: str, entry, active: bool) -> Adw.ActionRow:
        downloaded = is_downloaded(name)
        state = "active" if active else ("downloaded" if downloaded else "not downloaded")
        row = Adw.ActionRow(
            title=name,
            subtitle=f"~{entry.approx_size_mb} MB · {entry.language} · {entry.license} · {state}",
        )

        if not downloaded:
            button = Gtk.Button(label="Download")
            button.connect("clicked", lambda _b, n=name, r=row: self._on_download_clicked(n, r))
        elif not active:
            button = Gtk.Button(label="Use")
            button.connect("clicked", lambda _b, n=name: self._on_use_clicked(n))
        else:
            button = Gtk.Button(label="Clear")
            button.set_tooltip_text("Stop using this model (falls back to config.WHISPER_MODEL)")
            button.connect("clicked", lambda _b: self._on_use_clicked(None))
        button.set_valign(Gtk.Align.CENTER)
        row.add_suffix(button)

        if downloaded and not active:
            delete_button = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text="Delete")
            delete_button.set_valign(Gtk.Align.CENTER)
            delete_button.connect("clicked", lambda _b, n=name: self._on_delete_clicked(n))
            row.add_suffix(delete_button)

        return row

    def _on_use_clicked(self, name) -> None:
        set_active(name)
        self._refresh_models_group()

    def _on_delete_clicked(self, name: str) -> None:
        delete(name)
        self._refresh_models_group()

    def _on_download_clicked(self, name: str, row: Adw.ActionRow) -> None:
        row.set_subtitle(f"{row.get_subtitle()} - downloading…")
        row.set_sensitive(False)

        def worker():
            error = None
            try:
                download(name)
            except (IncompleteDownloadError, OSError) as exc:
                error = str(exc)
            GLib.idle_add(self._on_download_done, name, error)

        threading.Thread(target=worker, daemon=True).start()

    def _on_download_done(self, name: str, error) -> bool:
        if error:
            toast = Adw.Toast(title=f"{name} download failed: {error}", use_markup=False)
            self.add_toast(toast)
        self._refresh_models_group()
        return GLib.SOURCE_REMOVE

    def _privacy_page(self) -> Adw.PreferencesPage:
        page = Adw.PreferencesPage(title="Privacy", icon_name="channel-secure-symbolic")
        group = Adw.PreferencesGroup(title="What Pinky Flow stores")
        facts = [
            ("Audio", "Kept in memory only while recording. Never written to disk."),
            ("Settings and vocabulary", f"Local files under {VOCABULARY_PATH.parent}"),
            ("History", "Not recorded — no dictation log is kept. If history is added it will be "
                        "off unless you turn it on."),
            ("Network", "Dictation itself is fully offline. The only network use is "
                        "model downloads you start yourself on the Models page - "
                        "nothing is fetched automatically."),
            ("Telemetry", "None."),
        ]
        for title, subtitle in facts:
            group.add(Adw.ActionRow(title=title, subtitle=subtitle))
        page.add(group)
        self.original = OriginalTranscriptGroup(on_toast=self._toast)
        page.add(self.original)
        return page

    def _toast(self, message: str) -> None:
        self.add_toast(Adw.Toast(title=message, use_markup=False))
