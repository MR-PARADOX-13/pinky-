"""Tests for hotkey trigger status persistence (flow/hotkeys/status.py)."""

from flow.hotkeys.status import read_status, write_status


def test_read_status_returns_none_when_missing(tmp_path):
    assert read_status(tmp_path / "hotkey-status.json") is None


def test_write_then_read_round_trips(tmp_path):
    path = tmp_path / "pinky" / "hotkey-status.json"
    write_status("portal", "<Super><Alt>d", path)

    status = read_status(path)

    assert status["trigger"] == "portal"
    assert status["bound_key"] == "<Super><Alt>d"
    assert "updated_at" in status


def test_write_status_with_no_bound_key(tmp_path):
    path = tmp_path / "hotkey-status.json"
    write_status("none", None, path)

    assert read_status(path) == {
        "trigger": "none",
        "bound_key": None,
        "updated_at": read_status(path)["updated_at"],
    }


def test_read_status_ignores_corrupt_file(tmp_path):
    path = tmp_path / "hotkey-status.json"
    path.write_text("not json")
    assert read_status(path) is None
