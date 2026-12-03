"""Main window: live state, start/stop, output mode, and a copy button
for review mode. A thin client over the D-Bus service (flow/service.py) -
no pipeline logic lives here.
"""

from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from flow.cli import FlowClient
from flow.insert.clipboard import ClipboardInserter
from flow.ui.assets import animation_path, icon_path
from flow.ui.preferences import FlowPreferences

_STATE_LABELS = {
    "idle": ("Ready to dictate", "audio-input-microphone-symbolic", "pinky-state-idle"),
    "recording": ("Listening", "media-record-symbolic", "pinky-state-recording"),
    "processing": ("Transcribing", "emblem-synchronizing-symbolic", "pinky-state-processing"),
    "inserting": ("Delivering", "emblem-ok-symbolic", "pinky-state-processing"),
}
_STATE_CSS_CLASSES = {
    "pinky-state-idle",
    "pinky-state-recording",
    "pinky-state-processing",
    "pinky-state-complete",
}


class FlowWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application):
        super().__init__(application=app, title="Pinky Flow")
        self.set_default_size(460, 640)
        self.add_css_class("pinky-window")
        self.set_icon_name("io.github.pinky.FlowUI")

        self._client: FlowClient | None = None
        self._last_transcript = ""
        self._updating_mode_switch = False
        self._firstrun = None

        preferences_action = Gio.SimpleAction.new("preferences", None)
        preferences_action.connect("activate", self._on_preferences)
        self.add_action(preferences_action)
        setup_action = Gio.SimpleAction.new("setup", None)
        setup_action.connect("activate", lambda *_: self._show_firstrun())
        self.add_action(setup_action)

        header = Adw.HeaderBar()
        header.add_css_class("flat")
        menu = Gio.Menu()
        menu.append("Set up…", "win.setup")
        menu.append("Preferences", "win.preferences")
        menu.append("Quit", "app.quit")
        menu_button = Gtk.MenuButton(icon_name="open-menu-symbolic", tooltip_text="Main menu")
        menu_button.set_menu_model(menu)
        header.pack_end(menu_button)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        content.append(self._build_hero())
        content.append(self._build_controls())

        toolbar_view = Adw.ToolbarView()
        toolbar_view.add_top_bar(header)
        toolbar_view.set_content(content)
        self.set_content(toolbar_view)

        self._connect_service()

        from flow import firstrun

        if not firstrun.is_done():
            GLib.idle_add(lambda: self._show_firstrun() and False)

    def _build_hero(self) -> Gtk.Widget:
        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        hero.add_css_class("pinky-hero")
        hero.set_margin_top(24)
        hero.set_margin_bottom(8)
        hero.set_margin_start(24)
        hero.set_margin_end(24)
        hero.set_halign(Gtk.Align.FILL)

        icon = icon_path()
        if icon:
            picture = Gtk.Picture.new_for_filename(str(icon))
            picture.set_content_fit(Gtk.ContentFit.CONTAIN)
            picture.set_size_request(120, 120)
            picture.add_css_class("pinky-hero-icon")
            hero.append(picture)

        self._title = Gtk.Label(label="Pinky Flow")
        self._title.add_css_class("pinky-title")
        hero.append(self._title)

        self._state_label = Gtk.Label(label="Ready to dictate")
        self._state_label.add_css_class("pinky-state-label")
        hero.append(self._state_label)

        self._detail_label = Gtk.Label(
            label="Offline voice dictation. Your audio stays on this machine."
        )
        self._detail_label.add_css_class("pinky-detail")
        self._detail_label.set_wrap(True)
        self._detail_label.set_justify(Gtk.Justification.CENTER)
        self._detail_label.set_max_width_chars(42)
        hero.append(self._detail_label)

        animation = animation_path()
        self._video = None
        if animation:
            video = Gtk.Video.new_for_filename(str(animation))
            video.set_autoplay(True)
            video.set_loop(True)
            video.set_size_request(320, 180)
            video.add_css_class("pinky-hero-video")
            try:
                video.set_graphics_offload(Gtk.GraphicsOffloadEnabled.ENABLED)
            except Exception:
                pass
            self._video = video
            hero.append(video)

        return hero

    def _build_controls(self) -> Gtk.Widget:
        clamp = Adw.Clamp(maximum_size=560)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        box.set_margin_top(8)
        box.set_margin_bottom(24)
        box.set_margin_start(24)
        box.set_margin_end(24)

        self._toggle_button = Gtk.Button(label="Start Dictation")
        self._toggle_button.add_css_class("pinky-accent")
        self._toggle_button.add_css_class("pill")
        self._toggle_button.add_css_class("pinky-toggle")
        self._toggle_button.connect("clicked", self._on_toggle_clicked)
        box.append(self._toggle_button)

        mode_group = Adw.PreferencesGroup()
        mode_group.add_css_class("pinky-group")
        self._mode_row = Adw.ComboRow(title="Output mode")
        self._mode_row.set_model(Gtk.StringList.new(["clipboard", "insert", "review"]))
        self._mode_row.set_subtitle("clipboard=copy, insert=try direct insertion, review=manual")
        self._mode_row.connect("notify::selected", self._on_mode_selected)
        mode_group.add(self._mode_row)
        box.append(mode_group)

        transcript_group = Adw.PreferencesGroup(title="Last transcript")
        transcript_group.add_css_class("pinky-group")
        self._transcript_label = Gtk.Label(label="No transcript yet.")
        self._transcript_label.set_wrap(True)
        self._transcript_label.set_xalign(0)
        self._transcript_label.set_selectable(True)
        self._transcript_label.add_css_class("pinky-transcript")
        transcript_row = Adw.ActionRow()
        transcript_row.set_child(self._transcript_label)
        transcript_group.add(transcript_row)
        box.append(transcript_group)

        self._copy_button = Gtk.Button(label="Copy Transcript")
        self._copy_button.add_css_class("pinky-secondary")
        self._copy_button.set_sensitive(False)
        self._copy_button.connect("clicked", self._on_copy_clicked)
        box.append(self._copy_button)

        clamp.set_child(box)
        return clamp

    def _connect_service(self) -> None:
        try:
            client = FlowClient()
            client.bus.add_signal_receiver(
                self._on_state_changed,
                signal_name="StateChanged",
                bus_name=FlowClient.BUS_NAME,
                path=FlowClient.OBJECT_PATH,
                dbus_interface=FlowClient.INTERFACE,
            )
            client.bus.add_signal_receiver(
                self._on_transcript,
                signal_name="TranscriptReady",
                bus_name=FlowClient.BUS_NAME,
                path=FlowClient.OBJECT_PATH,
                dbus_interface=FlowClient.INTERFACE,
            )
            client.bus.add_signal_receiver(
                self._on_error,
                signal_name="Error",
                bus_name=FlowClient.BUS_NAME,
                path=FlowClient.OBJECT_PATH,
                dbus_interface=FlowClient.INTERFACE,
            )
            client.bus.add_signal_receiver(
                self._on_mode_changed,
                signal_name="ModeChanged",
                bus_name=FlowClient.BUS_NAME,
                path=FlowClient.OBJECT_PATH,
                dbus_interface=FlowClient.INTERFACE,
            )
            state = client.state()
            mode = client.mode()
        except Exception:
            self._apply_disconnected()
            return

        self._client = client
        self._apply_state(state)
        self._set_mode_switch(mode)

    def _apply_disconnected(self) -> None:
        self._state_label.set_label("Service not running")
        self._detail_label.set_label("Start it with: systemctl --user start pinky-flow.service")
        self._toggle_button.set_sensitive(False)
        self._mode_row.set_sensitive(False)
        self._copy_button.set_sensitive(False)

    def _on_toggle_clicked(self, _button: Gtk.Button) -> None:
        if self._client:
            self._client.toggle()

    def _on_mode_selected(self, row: Adw.ComboRow, _pspec) -> None:
        if self._updating_mode_switch or not self._client:
            return
        selected = row.get_selected()
        modes = ["clipboard", "insert", "review"]
        if 0 <= selected < len(modes):
            self._client.set_mode(modes[selected])

    def _on_copy_clicked(self, _button: Gtk.Button) -> None:
        if self._last_transcript:
            ClipboardInserter().copy_to_clipboard(self._last_transcript)

    def _on_preferences(self, _action, _param) -> None:
        FlowPreferences().present(self)

    def _show_firstrun(self) -> None:
        from flow.ui.firstrun import FirstRunDialog

        def closed(*_):
            self._firstrun = None

        self._firstrun = FirstRunDialog(client=self._client)
        self._firstrun.connect("closed", closed)
        self._firstrun.present(self)

    def _forward(self, method: str, value: str) -> bool:
        if self._firstrun is not None:
            getattr(self._firstrun, method)(value)
        return GLib.SOURCE_REMOVE

    def _on_state_changed(self, _old: str, new: str) -> None:
        GLib.idle_add(self._apply_state, new)
        GLib.idle_add(self._forward, "on_state_changed", str(new))

    def _on_transcript(self, text: str) -> None:
        GLib.idle_add(self._set_transcript, text)
        GLib.idle_add(self._forward, "on_transcript", str(text))

    def _on_error(self, message: str) -> None:
        GLib.idle_add(self._detail_label.set_label, str(message))
        GLib.idle_add(self._forward, "on_error", str(message))

    def _on_mode_changed(self, mode: str) -> None:
        GLib.idle_add(self._set_mode_switch, mode)

    def _set_transcript(self, text: str) -> bool:
        self._last_transcript = text or ""
        self._copy_button.set_sensitive(bool(self._last_transcript))
        if self._last_transcript:
            self._transcript_label.set_label(self._last_transcript)
            self._detail_label.set_label("Transcript ready.")
        else:
            self._transcript_label.set_label("No transcript yet.")
        return GLib.SOURCE_REMOVE

    def _apply_state(self, state: str) -> bool:
        label, _icon, css_class = _STATE_LABELS.get(
            state, (state.capitalize(), "audio-input-microphone-symbolic", "pinky-state-idle")
        )
        self._state_label.set_label(label)
        self._toggle_button.set_label("Stop Dictation" if state == "recording" else "Start Dictation")
        self._toggle_button.set_sensitive(self._client is not None)
        for existing in _STATE_CSS_CLASSES:
            self.remove_css_class(existing)
        self.add_css_class(css_class)
        if state == "recording":
            self._detail_label.set_label("Listening. Speak naturally, then stop when done.")
        elif state == "processing":
            self._detail_label.set_label("Transcribing locally.")
        elif state == "inserting":
            self._detail_label.set_label("Delivering transcript.")
        elif not self._last_transcript:
            self._detail_label.set_label("Offline voice dictation. Your audio stays on this machine.")
        return GLib.SOURCE_REMOVE

    def _set_mode_switch(self, mode: str) -> bool:
        self._updating_mode_switch = True
        modes = ["clipboard", "insert", "review"]
        if mode in modes:
            self._mode_row.set_selected(modes.index(mode))
        self._updating_mode_switch = False
        return GLib.SOURCE_REMOVE
