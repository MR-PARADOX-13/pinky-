"""CLI fallback for hotkey registration.

If xdg-desktop-portal GlobalShortcuts is not available, users can manually
bind hotkeys in their desktop environment to run:
    pinky-flow toggle

This is the fallback when portal shortcuts are not available.
"""

from flow.hotkeys import HotkeyManager


class CLIHotkeyManager(HotkeyManager):
    """Fallback hotkey manager: CLI-based (manual binding)."""

    trigger_name = "cli_fallback"

    def __init__(self):
        print(
            "Using CLI-based hotkey manager. "
            "Bind hotkeys manually to: pinky-flow <action>"
        )

    def register(self, action: str, callback) -> bool:
        """Cannot actually register hotkeys; just notes that it's available via CLI.

        Returns:
            True (always, since CLI is always available).
        """
        print(
            f"To activate '{action}', run: pinky-flow {action}\n"
            f"You can bind this in your desktop environment:"
        )

        if action == "toggle":
            print("  GNOME: Settings → Keyboard → Custom Shortcuts → Add")
            print("    Name: 'Pinky Toggle'")
            print("    Command: 'pinky-flow toggle'")
            print("    Shortcut: (press your preferred key combo)")
            print()
            print("  KDE: System Settings → Shortcuts → Custom Shortcuts → Edit → New Group")
            print("    Then: New → Command/URL")
            print("    Name: 'Pinky Toggle'")
            print("    Command: 'pinky-flow toggle'")
        else:
            print(f"  Run: pinky-flow {action}")

        return True

    def unregister(self, action: str) -> bool:
        """Cannot unregister CLI bindings; just returns True.

        Returns:
            True.
        """
        return True

    def describe(self, action: str) -> str:
        return f"run `pinky-flow {action}` (bind it to a custom shortcut yourself)"
