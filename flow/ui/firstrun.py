"""First-run setup: model, microphone, shortcut, automatic typing, a test.

Shown by FlowWindow when ~/.config/pinky/first-run-done is missing. Every
step is optional except having a model; nothing here downloads without a
click. Logic lives in flow/firstrun.py and flow/models/manager.py.
"""

import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk

from flow import firstrun
from flow.models import manager


def _in_thread(work, done):
    """Runs work() off the UI thread, then done(result_or_exception) on it."""
    def run():
        try:
            result = work()
        except Exception as error:  # surfaced in the UI, never swallowed
            result = error
        GLib.idle_add(lambda: done(result) and False)

    threading.Thread(target=run, daemon=True).start()


class FirstRunDialog(Adw.Dialog):
    def __init__(self, client=None, on_finished=None):
        super().__init__(title="Set up Pinky Flow", content_width=560, content_height=720)
        self._client = client
        self._on_finished = on_finished
        self._model_rows = {}
        self._downloading = None
        self._recommended = None

        page = Adw.PreferencesPage(
            description="Private dictation for your desktop. Audio and text stay on this computer.",
        )
        self._model_group = Adw.PreferencesGroup(
            title="1. Speech model",
            description="Dictation runs on this computer. Pick a model to download once; "
                        "after that Pinky Flow never needs the internet.",
        )
        import_button = Gtk.Button(label="Import folder…", valign=Gtk.Align.CENTER)
        import_button.add_css_class("flat")
        import_button.connect("clicked", self._on_import_clicked)
        self._model_group.set_header_suffix(import_button)
        page.add(self._model_group)
        page.add(self._microphone_group())
        page.add(self._shortcut_group())
        page.add(self._typing_group())
        page.add(self._test_group())

        self._finish_button = Gtk.Button(label="Finish")
        self._finish_button.add_css_class("suggested-action")
        self._finish_button.connect("clicked", lambda _b: self._finish())
        header = Adw.HeaderBar()
        header.pack_end(self._finish_button)
        self._toasts = Adw.ToastOverlay(child=page)
        view = Adw.ToolbarView(content=self._toasts)
        view.add_top_bar(header)
        self.set_child(view)

        self._refresh_models()
        _in_thread(firstrun.recommended_model, self._on_recommendation)

    def _toast(self, text: str) -> None:
        self._toasts.add_toast(Adw.Toast(title=text, timeout=6, use_markup=False))

    # ---- 1. model ------------------------------------------------------

    def _on_recommendation(self, result) -> bool:
        self._recommended = None if isinstance(result, Exception) else result
        self._refresh_models()
        return True

    def _refresh_models(self) -> None:
        for row in self._model_rows.values():
            self._model_group.remove(row)
        self._model_rows = {}
        active = firstrun.usable_model()
        names = sorted(manager.CATALOG, key=lambda n: (n != self._recommended, manager.CATALOG[n].approx_size_mb))
        for name in names:
            row = self._model_row(name, active)
            self._model_rows[name] = row
            self._model_group.add(row)
        self._finish_button.set_sensitive(active is not None and self._downloading is None)
        self._finish_button.set_tooltip_text(None if active else "Install a speech model first")

    def _model_row(self, name: str, active) -> Adw.ActionRow:
        entry = manager.CATALOG[name]
        title = f"{name} — recommended for this computer" if name == self._recommended else name
        row = Adw.ActionRow(
            title=title,
            subtitle=f"{firstrun.TRADEOFFS[name]}\n~{entry.approx_size_mb} MB · "
                     f"{'English' if entry.language == 'en' else 'Many languages'} · {entry.license} licence",
        )
        row.set_subtitle_lines(2)
        if name == active:
            row.add_suffix(Gtk.Image(icon_name="object-select-symbolic", tooltip_text="In use"))
        elif manager.is_downloaded(name):
            use = Gtk.Button(label="Use", valign=Gtk.Align.CENTER)
            use.connect("clicked", lambda _b: (manager.set_active(name), self._refresh_models()))
            row.add_suffix(use)
        elif self._downloading == name:
            bar = Gtk.ProgressBar(valign=Gtk.Align.CENTER, show_text=True, width_request=140)
            row.add_suffix(bar)
            GLib.timeout_add(500, self._update_progress, name, bar)
        else:
            button = Gtk.Button(label="Download", valign=Gtk.Align.CENTER)
            button.set_sensitive(self._downloading is None)
            button.connect("clicked", lambda _b: self._start_download(name))
            row.add_suffix(button)
        return row

    def _start_download(self, name: str) -> None:
        self._downloading = name
        self._refresh_models()
        _in_thread(lambda: manager.download(name), lambda result: self._download_done(name, result))

    def _update_progress(self, name: str, bar: Gtk.ProgressBar) -> bool:
        if self._downloading != name:
            return False
        total = manager.CATALOG[name].approx_size_mb * 1_000_000
        done = manager.downloaded_bytes(name)
        bar.set_fraction(min(done / total, 1.0))
        bar.set_text(f"{done / 1e6:.0f} / {total / 1e6:.0f} MB")
        return True

    def _download_done(self, name: str, result) -> bool:
        self._downloading = None
        if isinstance(result, Exception):
            self._toast(f"Download of {name} failed: {result}. Try again; it resumes where it stopped.")
        else:
            manager.set_active(name)
            self._toast(f"{name} installed. Dictation now works offline.")
        self._refresh_models()
        return True

    def _on_import_clicked(self, _button) -> None:
        dialog = Gtk.FileDialog(title="Choose a faster-whisper model folder")
        dialog.select_folder(self.get_root(), None, self._on_import_chosen)

    def _on_import_chosen(self, dialog, result) -> None:
        try:
            folder = dialog.select_folder_finish(result)
        except GLib.Error:
            return  # cancelled
        try:
            name = manager.import_model(folder.get_path())
            self._toast(f"Imported {name}.")
        except Exception as error:
            self._toast(f"Could not import: {error}")
        self._refresh_models()

    # ---- 2. microphone -------------------------------------------------

    def _microphone_group(self) -> Adw.PreferencesGroup:
        group = Adw.PreferencesGroup(title="2. Microphone")
        row = Adw.ActionRow(title="Test your microphone", subtitle="Say a few words after clicking Test.",
                             use_markup=False)  # device names and errors are not markup
        button = Gtk.Button(label="Test", valign=Gtk.Align.CENTER)

        def done(result):
            ok, message = result if isinstance(result, tuple) else (False, str(result))
            row.set_subtitle(message)
            button.set_sensitive(True)
            button.set_label("Test again")
            return True

        def clicked(_b):
            button.set_sensitive(False)
            row.set_subtitle("Listening for 1.5 seconds…")
            _in_thread(firstrun.check_microphone, done)

        button.connect("clicked", clicked)
        row.add_suffix(button)
        group.add(row)
        return group

    # ---- 3. shortcut ---------------------------------------------------

    def _shortcut_group(self) -> Adw.PreferencesGroup:
        from config import HOTKEY_DEFAULT_TRIGGER
        from flow.hotkeys import gnome

        group = Adw.PreferencesGroup(
            title="3. Keyboard shortcut",
            description="Press it to start, speak, press it again to stop.",
        )
        accel = HOTKEY_DEFAULT_TRIGGER
        label = Gtk.accelerator_get_label(*Gtk.accelerator_parse(accel)[1:]) or accel
        try:
            current = gnome.installed_binding()
        except Exception:
            current = None
        row = Adw.ActionRow(title=f"Use {label}")
        if current:
            current_label = Gtk.accelerator_get_label(*Gtk.accelerator_parse(current)[1:]) or current
            row.set_subtitle(f"Set up: {current_label}. Change it in Settings › Keyboard › Custom Shortcuts.")
            group.add(row)
            return group
        button = Gtk.Button(label="Set up", valign=Gtk.Align.CENTER)

        def clicked(_b):
            try:
                conflicts = gnome.find_conflicts(accel)
                if conflicts:
                    row.set_subtitle(f"Already used by {', '.join(conflicts)}. "
                                     "Add your own in Settings › Keyboard › Custom Shortcuts "
                                     "with the command: pinky-flow toggle")
                    return
                gnome.install(accel)
                row.set_subtitle("Done.")
                button.set_sensitive(False)
            except Exception as error:
                row.set_subtitle(f"Could not set it ({error}). Add it in Settings › Keyboard › Custom Shortcuts "
                                 f"with the command: {gnome.TOGGLE_COMMAND}")

        button.connect("clicked", clicked)
        row.add_suffix(button)
        group.add(row)
        return group

    # ---- 4. automatic typing -------------------------------------------

    def _typing_group(self) -> Adw.PreferencesGroup:
        group = Adw.PreferencesGroup(
            title="4. Type into apps (optional)",
            description="Without this, text is copied and you press Ctrl+V. With it, Pinky pastes "
                        "for you. Your desktop asks once for keyboard access.",
        )
        row = Adw.ActionRow(title="Paste into the focused app automatically")
        button = Gtk.Button(label="Allow…", valign=Gtk.Align.CENTER)

        def done(result):
            if isinstance(result, Exception):
                row.set_subtitle(f"Not enabled: {result}. Text will be copied to the clipboard instead.")
                button.set_sensitive(True)
                return True
            self._set_mode("insert")
            row.set_subtitle("Enabled.")
            return True

        def clicked(_b):
            from flow.insert.portal import PortalInserter

            button.set_sensitive(False)
            row.set_subtitle("Approve the desktop's dialog…")
            _in_thread(lambda: PortalInserter().setup(), done)

        button.connect("clicked", clicked)
        row.add_suffix(button)
        group.add(row)
        return group

    def _set_mode(self, mode: str) -> None:
        if self._client is not None:
            try:
                self._client.set_mode(mode)
                return
            except Exception:
                pass
        from flow.mode import save_mode

        save_mode(mode)

    # ---- 5. test -------------------------------------------------------

    def _test_group(self) -> Adw.PreferencesGroup:
        group = Adw.PreferencesGroup(title="5. Try it")
        self._test_row = Adw.ActionRow(
            title="Test dictation",
            subtitle="Click Start, say a sentence, click Stop." if self._client
            else "Start the service first: systemctl --user start pinky-flow",
        )
        self._test_row.set_subtitle_lines(4)
        self._test_button = Gtk.Button(label="Start", valign=Gtk.Align.CENTER, sensitive=self._client is not None)
        self._test_button.connect("clicked", self._on_test_clicked)
        self._test_row.add_suffix(self._test_button)
        group.add(self._test_row)
        return group

    def _on_test_clicked(self, _button) -> None:
        try:
            self._client.toggle()
        except Exception as error:
            self._test_row.set_subtitle(f"Service error: {error}")

    def on_state_changed(self, state: str) -> None:
        """Forwarded by FlowWindow while this dialog is open."""
        labels = {"idle": "Start", "recording": "Stop", "processing": "Transcribing…", "inserting": "…"}
        self._test_button.set_label(labels.get(state, "Start"))
        self._test_button.set_sensitive(state in ("idle", "recording"))
        if state == "recording":
            self._test_row.set_subtitle("Listening… click Stop when done.")

    def on_transcript(self, text: str) -> None:
        self._test_row.set_subtitle(f"Heard: “{text}”" if text else "Nothing was recognised. Try again closer to the mic.")

    def on_error(self, message: str) -> None:
        self._test_row.set_subtitle(message)

    # ---- finish --------------------------------------------------------

    def _finish(self) -> None:
        firstrun.mark_done()
        self.close()
        if self._on_finished:
            self._on_finished()
