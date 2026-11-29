"""Entry point for `pinky-flow-ui`.

Needs PyGObject plus libadwaita's GI typelib (`gir1.2-adw-1` on
Debian/Ubuntu - not a pip package; see the `dbus` extra in pyproject.toml).
"""

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from pathlib import Path

from gi.repository import Adw, Gdk, Gio, Gtk

from flow.ui.style import STYLE_CSS
from flow.ui.window import FlowWindow

ICON_NAME = "io.github.pinky.FlowUI"


class FlowApplication(Adw.Application):
    def __init__(self):
        super().__init__(application_id="io.github.pinky.FlowUI")
        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", lambda *_: self.quit())
        self.add_action(quit_action)
        self.set_accels_for_action("app.quit", ["<Control>q"])
        self.set_accels_for_action("win.preferences", ["<Control>comma"])

    def do_activate(self) -> None:
        if not self.props.active_window:
            provider = Gtk.CssProvider()
            provider.load_from_data(STYLE_CSS.encode())
            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
            self._register_icon_theme()
        window = self.props.active_window or FlowWindow(self)
        window.present()

    @staticmethod
    def _register_icon_theme() -> None:
        display = Gdk.Display.get_default()
        if not display:
            return
        icon_theme = Gtk.IconTheme.get_for_display(display)
        assets_icons = Path(__file__).resolve().parents[2] / "assets" / "icons"
        if assets_icons.is_dir():
            icon_theme.add_search_path(str(assets_icons))
        Gtk.Window.set_default_icon_name(ICON_NAME)


def main() -> None:
    FlowApplication().run(None)


if __name__ == "__main__":
    main()
