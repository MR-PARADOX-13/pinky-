"""Hotkey integration for Pinky Flow.

Supports:
1. xdg-desktop-portal GlobalShortcuts (Wayland + X11, recommended)
2. CLI fallback: pinky-flow toggle (for custom desktop shortcuts)
"""

from typing import Optional, Callable


class HotkeyManager:
    """Base hotkey manager interface."""

    # "portal" | "cli_fallback" - which trigger this instance is, for
    # status reporting (flow/hotkeys/status.py, `pinky-flow diagnose`).
    trigger_name = "none"

    def register(self, action: str, callback: Callable[[], None]) -> bool:
        """Register a hotkey action.

        Args:
            action: action name (e.g., "toggle")
            callback: function to call when hotkey is pressed

        Returns:
            True if registered successfully.
        """
        raise NotImplementedError

    def unregister(self, action: str) -> bool:
        """Unregister a hotkey action.

        Returns:
            True if unregistered successfully.
        """
        raise NotImplementedError

    def describe(self, action: str) -> Optional[str]:
        """Human-readable bound trigger for an already-registered
        action, or None if unknown/not yet bound."""
        return None


def get_hotkey_manager(prefer_portal: bool = True) -> HotkeyManager:
    """Get the best available hotkey manager for this desktop environment.

    prefer_portal=False skips the portal attempt entirely (see
    config.HOTKEY_ENABLE_PORTAL - confirmed live that this GNOME
    version's GlobalShortcuts backend ignores the preferred trigger and
    silently binds Ctrl+D, which conflicts with terminal EOF) and goes
    straight to the CLI fallback, which only prints instructions - the
    real binding then comes entirely from
    scripts/flow/install-hotkey-fallback.sh's gsettings custom shortcut.
    """
    if prefer_portal:
        try:
            from flow.hotkeys.portal import PortalHotkeyManager
            return PortalHotkeyManager()
        except ImportError:
            pass

    # Fallback: CLI-only (user must bind hotkey to `pinky-flow toggle`)
    from flow.hotkeys.cli import CLIHotkeyManager
    return CLIHotkeyManager()
