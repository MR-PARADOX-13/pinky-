"""Preferences → General → Dictation drives the real settings file.
Runs GTK in a subprocess under Xvfb with a throwaway HOME."""

import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from flow.ui.dictation import language_warning

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = textwrap.dedent(r'''
    import json, sys
    sys.path.insert(0, sys.argv[1])
    import gi
    gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
    from gi.repository import Adw
    Adw.init()
    from config import SETTINGS_PATH
    from flow.ui.dictation import DictationGroup

    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps({"version": 1, "input_device": "Old USB Mic & Co"}))
    toasts = []
    group = DictationGroup(on_toast=toasts.append, mics=[("Built-in Mic", "Built-in Mic"), ("alsa_input.usb", "USB Headset")])
    model = group.microphone.get_model()
    names = [model.get_string(i) for i in range(model.get_n_items())]
    # an unplugged saved mic stays selected and visible, never silently dropped
    assert names == ["System default", "Built-in Mic", "USB Headset", "Old USB Mic & Co (not connected)"], names
    assert group.microphone.get_selected() == 3

    group.microphone.set_selected(1)
    assert json.loads(SETTINGS_PATH.read_text())["input_device"] == "Built-in Mic"
    group.microphone.set_selected(2)
    assert json.loads(SETTINGS_PATH.read_text())["input_device"] == "alsa_input.usb"  # stores the node, shows the name
    group.microphone.set_selected(0)
    assert json.loads(SETTINGS_PATH.read_text())["input_device"] == ""

    codes = group._codes
    group.language.set_selected(codes.index("te"))
    saved = json.loads(SETTINGS_PATH.read_text())
    assert saved["language"] == "te" and saved["input_device"] == "", saved
    assert "multilingual" in group.language.get_subtitle()  # no model installed in this HOME
    labels = group.language.get_model()
    assert labels.get_string(codes.index("te")) == "Telugu (untested)"
    assert labels.get_string(codes.index("en")) == "English"
    assert toasts == []
    print("UI OK")
''')


@pytest.mark.skipif(shutil.which("xvfb-run") is None, reason="xvfb-run not installed")
def test_dictation_group_saves_microphone_and_language(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DISPLAY", "WAYLAND", "DBUS"))}
    env.update(HOME=str(tmp_path), GDK_BACKEND="x11", XDG_CONFIG_HOME=str(tmp_path / ".config"),
               XDG_DATA_HOME=str(tmp_path / ".local/share"),
               DBUS_SESSION_BUS_ADDRESS="unix:path=/nonexistent")
    script = tmp_path / "ui_check.py"
    script.write_text(SCRIPT)
    result = subprocess.run(["xvfb-run", "-a", sys.executable, str(script), str(ROOT)],
                            capture_output=True, text=True, env=env, timeout=120)
    assert "UI OK" in result.stdout, result.stdout + result.stderr


def test_language_warnings_are_honest_about_the_model():
    assert "Measured" in language_warning("en", None)
    assert "multilingual" in language_warning("hi", "base.en")
    assert "multilingual" in language_warning("hi", None)
    assert "Not yet tested" in language_warning("hi", "large-v3-turbo")
    assert "never translated" in language_warning("te", "small")
    assert "Unreliable" in language_warning("auto", "small")


def test_microphones_use_desktop_names_when_pipewire_knows_them():
    from flow.audio.capture import list_microphones
    devices = [{"name": "sof-hda-dsp: - (hw:0,0)"}, {"name": "default"},
               {"name": "alsa_input.Mic1__source"}, {"name": "alsa_input.Mic1__source"}]
    sources = {"alsa_input.Mic1__source": "Digital Microphone", "alsa_input.unplugged": "Gone"}
    assert list_microphones(devices, sources) == [("alsa_input.Mic1__source", "Digital Microphone")]
    # without PipeWire: every input, de-duplicated
    assert list_microphones(devices, {}) == [("sof-hda-dsp: - (hw:0,0)", "sof-hda-dsp: - (hw:0,0)"),
                                             ("default", "default"),
                                             ("alsa_input.Mic1__source", "alsa_input.Mic1__source")]
