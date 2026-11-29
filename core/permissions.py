import shlex

from config import REQUIRE_CONFIRMATION


class PermissionManager:

    DANGEROUS_WORDS = {
        "rm",
        "rmdir",
        "mkfs",
        "dd",
        "shutdown",
        "reboot",
        "poweroff",
        "chmod",
        "chown",
        "kill",
        "pkill",
        "systemctl",
        "apt",
        "sudo",
        "mount",
        "umount",
        "fdisk",
        "parted",
    }

    def __init__(self, confirm_callback=None):
        """confirm_callback(description) -> bool, used by confirm()
        instead of the terminal input() prompt - e.g. flow/service.py
        passes one with no interactive terminal (D-Bus service)."""
        self._confirm_callback = confirm_callback or self._confirm_via_input

    def requires_confirmation(
        self,
        command,
    ):
        if not REQUIRE_CONFIRMATION:
            return False

        try:
            parts = shlex.split(
                command
            )
        except ValueError:
            return True

        return any(
            part in self.DANGEROUS_WORDS
            for part in parts
        )

    def confirm(self, description):
        return self._confirm_callback(description)

    @staticmethod
    def _confirm_via_input(description):
        answer = input(
            "\n⚠️ PINKY SECURITY CHECK\n"
            f"{description}\n"
            "Continue? [y/N]: "
        )

        return (
            answer.strip().lower()
            in {"y", "yes"}
        )
