"""Tests for hotkey managers."""

from unittest.mock import Mock, patch, MagicMock

from flow.hotkeys import get_hotkey_manager
from flow.hotkeys.cli import CLIHotkeyManager
from flow.hotkeys.portal import PortalHotkeyManager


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


def test_cli_hotkey_describe_mentions_the_command():
    manager = CLIHotkeyManager()
    assert "pinky-flow toggle" in manager.describe("toggle")


def test_cli_hotkey_trigger_name():
    assert CLIHotkeyManager.trigger_name == "cli_fallback"


# PortalHotkeyManager: pure-logic pieces, built via __new__ to skip the
# real xdg-desktop-portal connection its __init__ makes (exercised live,
# not under pytest - see docs/PINKY_FLOW_AUDIT.md).

def _bare_portal_manager():
    manager = object.__new__(PortalHotkeyManager)
    manager._callbacks = {}
    manager._bound_triggers = {}
    manager._session_handle = "/org/freedesktop/portal/desktop/session/1_0/pinkyflow"
    return manager


def test_portal_trigger_name():
    assert PortalHotkeyManager.trigger_name == "portal"


def test_portal_describe_unknown_action_returns_none():
    manager = _bare_portal_manager()
    assert manager.describe("toggle") is None


def test_portal_describe_returns_bound_trigger():
    manager = _bare_portal_manager()
    manager._bound_triggers["toggle"] = "<Super><Alt>d"
    assert manager.describe("toggle") == "<Super><Alt>d"


def test_portal_activated_signal_invokes_matching_callback():
    manager = _bare_portal_manager()
    callback = Mock()
    manager._callbacks["toggle"] = callback

    manager._on_shortcut_activated(manager._session_handle, "pinky.toggle", 12345, {})

    callback.assert_called_once()


def test_portal_activated_signal_ignores_other_sessions():
    """Other apps' GlobalShortcuts sessions fire the same bus-wide
    Activated signal - a session_handle mismatch must not fire ours."""
    manager = _bare_portal_manager()
    callback = Mock()
    manager._callbacks["toggle"] = callback

    manager._on_shortcut_activated("/some/other/apps/session", "pinky.toggle", 12345, {})

    callback.assert_not_called()


def test_portal_activated_signal_swallows_callback_errors():
    manager = _bare_portal_manager()
    manager._callbacks["toggle"] = Mock(side_effect=RuntimeError("boom"))

    manager._on_shortcut_activated(manager._session_handle, "pinky.toggle", 12345, {})  # must not raise


def test_portal_register_app_id_failure_is_never_fatal():
    manager = _bare_portal_manager()
    bad_obj = MagicMock()

    with patch("dbus.Interface", side_effect=RuntimeError("no registry portal")):
        manager._register_app_id(bad_obj)  # must not raise


def test_get_hotkey_manager_skips_portal_when_not_preferred():
    """config.HOTKEY_ENABLE_PORTAL=False must route here: the portal
    binds Ctrl+D on this machine regardless of preferred_trigger, which
    conflicts with terminal EOF - prefer_portal=False must not even
    attempt a portal connection."""
    with patch("flow.hotkeys.portal.PortalHotkeyManager") as mock_portal_class:
        manager = get_hotkey_manager(prefer_portal=False)

        mock_portal_class.assert_not_called()
        assert isinstance(manager, CLIHotkeyManager)


# Integration tests: get_hotkey_manager() logic (requires portal setup)
