"""The Preferences Formatting page drives the real engine and the real
settings file. Runs GTK in a subprocess under Xvfb with a throwaway HOME."""

import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(shutil.which("xvfb-run") is None, reason="xvfb-run not installed")

SCRIPT = textwrap.dedent(r'''
    import json, sys
    sys.path.insert(0, sys.argv[1])
    import gi
    gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
    from gi.repository import Adw, GLib
    Adw.init()
    from config import SETTINGS_PATH
    from flow import settings
    from flow.text.engine import TextEngine
    from flow.ui.formatting import FormattingPage, OriginalTranscriptGroup
    from flow.ui.preferences import FlowPreferences

    toasts = []
    page = FormattingPage(on_toast=toasts.append)
    said = "um meet at 2 actually 3"

    # light (default): fillers stay, the correction is not applied
    page.set_input(said)
    assert page.output.get_label() == "Um meet at 2 actually 3.", page.output.get_label()

    # choosing Smart in the combo saves it and the preview follows the engine
    page._mode_row.set_selected(2)
    saved = json.loads(SETTINGS_PATH.read_text())
    assert saved["text_mode"] == "smart", saved
    expected = TextEngine.from_settings(settings.load().values).process(said).final
    assert page.output.get_label() == expected == "Meet at 3.", page.output.get_label()
    assert "correction" in page.changes.get_label()

    # switching a smart feature off is saved and changes the preview
    page._switches["self_corrections"].set_active(False)
    assert json.loads(SETTINGS_PATH.read_text())["self_corrections"] is False
    assert page.output.get_label() == "Meet at 2 actually 3."
    assert page._smart_group.get_sensitive()

    # a privacy change is not overwritten by later formatting changes
    group = OriginalTranscriptGroup(on_toast=toasts.append)
    group.keep.set_active(False)
    page._switches["lists"].set_active(False)
    saved = json.loads(SETTINGS_PATH.read_text())
    assert saved["keep_original"] is False and saved["lists"] is False, saved

    # restore defaults: formatting keys only
    page._on_reset(None)
    saved = json.loads(SETTINGS_PATH.read_text())
    assert saved["text_mode"] == "light" and saved["self_corrections"] is True
    assert saved["keep_original"] is False
    assert page.output.get_label() == "Um meet at 2 actually 3."
    assert not page._smart_group.get_sensitive()

    # a corrupt settings file does not stop the dialog from opening
    SETTINGS_PATH.write_text("{oops")
    prefs = FlowPreferences()
    assert prefs.formatting.output.get_label() == "Um so my goals are, first, finish the report at 2 actually 3, second, call Mary I mean Anna."

    # Paste original with no service running says so instead of failing
    group._on_paste(None)
    assert toasts[-1] == "Pinky Flow service is not running", toasts

    # Regression: error text with '<' (requests' ConnectTimeout) rendered as a blank toast.
    from gi.repository import Gtk
    error = "ConnectTimeoutError(<HTTPSConnection(host='x', port=443) at 0x1>, 'timed out') & more"
    prefs._on_download_done("base.en", error)
    prefs.present()
    for _ in range(50):
        GLib.MainContext.default().iteration(False)
    def labels(widget):
        child = widget.get_first_child()
        while child:
            if isinstance(child, Gtk.Label):
                yield child.get_text()
            yield from labels(child)
            child = child.get_next_sibling()
    shown = list(labels(prefs))
    assert any(error in text for text in shown), [t for t in shown if "failed" in t]
    print("UI OK")
''')


def test_formatting_page_uses_real_engine_and_settings(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DISPLAY", "WAYLAND", "DBUS"))}
    env.update(HOME=str(tmp_path), GDK_BACKEND="x11", XDG_CONFIG_HOME=str(tmp_path / ".config"),
               DBUS_SESSION_BUS_ADDRESS="unix:path=/nonexistent")
    script = tmp_path / "ui_check.py"
    script.write_text(SCRIPT)
    result = subprocess.run(
        ["xvfb-run", "-a", sys.executable, str(script), str(ROOT)],
        capture_output=True, text=True, env=env, timeout=120,
    )
    assert "UI OK" in result.stdout, result.stdout + result.stderr
