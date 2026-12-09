"""Preferences: validation, atomic writes, recovery, live reload."""

import json
import os
import threading
from unittest.mock import patch

import pytest

from flow import settings
from flow.settings import DEFAULTS, SCHEMA_VERSION, SettingsStore, load, save, validate


def test_missing_file_gives_defaults_with_light_mode(isolated_settings):
    loaded = load()
    assert loaded.values == DEFAULTS and not loaded.problems
    assert loaded.values["text_mode"] == "light"


def test_round_trip_is_versioned_and_private(isolated_settings):
    save({**DEFAULTS, "text_mode": "smart", "lists": False})
    data = json.loads(isolated_settings.read_text())
    assert data["version"] == SCHEMA_VERSION and data["text_mode"] == "smart" and data["lists"] is False
    assert oct(isolated_settings.stat().st_mode & 0o777) == "0o600"
    assert load().values["text_mode"] == "smart"


@pytest.mark.parametrize("key, value", [
    ("text_mode", "clever"), ("remove_fillers", "yes"), ("original_seconds", 5),
    ("original_seconds", 10_000), ("original_seconds", True), ("lists", 1),
])
def test_bad_values_fall_back_per_key(key, value):
    loaded = validate({"version": 1, key: value, "spoken_punctuation": True})
    assert loaded.values[key] == DEFAULTS[key]
    assert loaded.values["spoken_punctuation"] is True  # the good key survives
    assert any(key in p for p in loaded.problems)


def test_save_refuses_invalid_values_and_writes_nothing(isolated_settings):
    with pytest.raises(ValueError):
        save({**DEFAULTS, "text_mode": "clever"})
    assert not isolated_settings.exists()


def test_unknown_keys_and_other_versions_are_tolerated():
    loaded = validate({"version": 99, "future_thing": 1, "lists": False})
    assert loaded.values["lists"] is False
    assert any("future_thing" in p for p in loaded.problems)
    assert any("version" in p for p in loaded.problems)


@pytest.mark.parametrize("content", ["{not json", "[1, 2]", "", "null"])
def test_corrupt_file_recovers_to_defaults_and_keeps_a_copy(isolated_settings, content):
    isolated_settings.write_text(content)
    loaded = load()
    assert loaded.values == DEFAULTS and loaded.problems
    if content in ("{not json", ""):
        backup = isolated_settings.with_name(isolated_settings.name + ".invalid")
        assert backup.read_text() == content


def test_a_failed_write_leaves_the_old_file_intact(isolated_settings):
    save({**DEFAULTS, "text_mode": "smart"})
    with patch("flow.settings.json.dump", side_effect=OSError("disk full")):
        with pytest.raises(OSError):
            save({**DEFAULTS, "text_mode": "raw"})
    assert load().values["text_mode"] == "smart"
    assert [p.name for p in isolated_settings.parent.iterdir() if p.name.startswith(".settings-")] == []


def test_store_reloads_only_when_the_file_changes(isolated_settings):
    store = SettingsStore()
    first = store.current()
    assert store.current() is first  # cached
    save({**DEFAULTS, "text_mode": "smart"})
    os.utime(isolated_settings, ns=(1, 1))  # different mtime even on coarse clocks
    assert store.current()["text_mode"] == "smart"


def test_concurrent_writers_never_leave_a_torn_file(isolated_settings):
    def writer(mode):
        for _ in range(30):
            save({**DEFAULTS, "text_mode": mode})

    threads = [threading.Thread(target=writer, args=(m,)) for m in ("raw", "light", "smart")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    loaded = load()
    assert not loaded.problems and loaded.values["text_mode"] in ("raw", "light", "smart")


def test_controller_applies_new_settings_without_restart(isolated_settings):
    from flow.controller import FlowController

    controller = FlowController()
    assert controller.engine().mode == "light"
    save({**DEFAULTS, "text_mode": "smart"})
    os.utime(isolated_settings, ns=(2, 2))
    assert controller.engine().mode == "smart"
    assert controller.engine() is controller.engine()  # not rebuilt per call


def test_language_and_microphone_settings_are_validated():
    from flow.settings import validate
    good = validate({"language": "te", "input_device": "USB Audio Mic"})
    assert good.values["language"] == "te" and good.values["input_device"] == "USB Audio Mic"
    assert good.problems == ()
    bad = validate({"language": "klingon", "input_device": "x" * 300})
    assert bad.values["language"] == "en" and bad.values["input_device"] == ""
    assert len(bad.problems) == 2
    assert validate({"input_device": "mic\n\x1b[31m"}).values["input_device"] == ""
    assert validate({"input_device": 3}).values["input_device"] == ""
