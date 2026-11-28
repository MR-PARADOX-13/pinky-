"""Tests for output mode persistence (flow/mode.py)."""

import pytest

from flow.mode import load_mode, save_mode


def test_load_mode_defaults_to_clipboard_when_missing(tmp_path):
    path = tmp_path / "flow-mode.txt"
    assert load_mode(path) == "clipboard"


def test_save_then_load_round_trips(tmp_path):
    path = tmp_path / "pinky" / "flow-mode.txt"
    save_mode("review", path)
    assert load_mode(path) == "review"


def test_save_mode_rejects_unknown_value(tmp_path):
    path = tmp_path / "flow-mode.txt"
    with pytest.raises(ValueError):
        save_mode("insert", path)


def test_load_mode_ignores_corrupt_file(tmp_path):
    path = tmp_path / "flow-mode.txt"
    path.write_text("not-a-real-mode\n")
    assert load_mode(path) == "clipboard"
