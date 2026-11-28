"""Tests for hotkey managers."""

from unittest.mock import Mock, patch, MagicMock

from flow.hotkeys.cli import CLIHotkeyManager


def test_cli_hotkey_manager_always_succeeds():
    """CLI hotkey manager always returns True (can't actually register)."""
    manager = CLIHotkeyManager()
    callback = Mock()

    result = manager.register("toggle", callback)

    assert result is True


def test_cli_hotkey_unregister_always_succeeds():
    """CLI hotkey manager unregister always returns True."""
    manager = CLIHotkeyManager()

    result = manager.unregister("toggle")

    assert result is True


def test_cli_hotkey_register_multiple_actions():
    """CLI manager can 'register' multiple actions."""
    manager = CLIHotkeyManager()

    for action in ["toggle", "start", "stop", "cancel"]:
        result = manager.register(action, Mock())
        assert result is True


# Integration tests: get_hotkey_manager() logic (requires portal setup)
