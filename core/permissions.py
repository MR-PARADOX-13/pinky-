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

        answer = input(
            "\n⚠️ PINKY SECURITY CHECK\n"
            f"{description}\n"
            "Continue? [y/N]: "
        )

        return (
            answer.strip().lower()
            in {"y", "yes"}
        )
