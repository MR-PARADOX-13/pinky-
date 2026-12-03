"""Render the Preferences pages to PNG files (no screen capture needed).

    HOME=$(mktemp -d) xvfb-run -a python scripts/ui/screenshot_preferences.py OUT_DIR [smart]

Uses a throwaway HOME so your real settings are never touched. Each page
is drawn by GTK itself into a texture and saved.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from flow import settings  # noqa: E402
from flow.ui.preferences import FlowPreferences  # noqa: E402
from flow.ui.style import STYLE_CSS  # noqa: E402

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
if len(sys.argv) > 2 and sys.argv[2] == "smart":
    settings.save({**settings.DEFAULTS, "text_mode": "smart", "spoken_punctuation": True})


def snap(widget, name):
    paintable = Gtk.WidgetPaintable.new(widget)
    width, height = widget.get_width(), widget.get_height()
    snapshot = Gtk.Snapshot()
    paintable.snapshot(snapshot, width, height)
    node = snapshot.to_node()
    texture = widget.get_native().get_renderer().render_texture(node, None)
    texture.save_to_png(str(out / name))
    print(out / name)


def on_activate(app):
    css = Gtk.CssProvider()
    css.load_from_string(STYLE_CSS)
    Gtk.StyleContext.add_provider_for_display(
        Gtk.Widget.get_display(Gtk.Label()), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    window = Adw.ApplicationWindow(application=app, default_width=760, default_height=1500)
    window.add_css_class("pinky-window")
    prefs = FlowPreferences()
    prefs.set_content_width(720)
    prefs.set_content_height(1480)
    window.present()
    prefs.present(window)
    tag = sys.argv[2] if len(sys.argv) > 2 else "light"

    def shoot(step=[0]):
        if step[0] == 0:
            snap(prefs, f"preferences-formatting-{tag}.png")
            prefs.set_visible_page(prefs.privacy_page)
            step[0] = 1
            return True
        snap(prefs, f"preferences-privacy-{tag}.png")
        app.quit()
        return False

    GLib.timeout_add(1500, shoot)


app = Adw.Application(application_id="io.github.pinky.FlowScreenshot")
app.connect("activate", on_activate)
app.run([])
