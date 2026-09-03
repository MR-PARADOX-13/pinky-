import shlex
import subprocess

from config import (
    ALLOW_SHELL,
)

from core.permissions import (
    PermissionManager,
)


class LinuxTool:

    SAFE_COMMANDS = {
        "pwd",
        "whoami",
        "hostname",
        "uname",
        "date",
        "uptime",
        "ls",
        "df",
        "free",
        "ip",
        "ping",
        "which",
        "id",
        "lsb_release",
        "echo",
        "cat",
        "head",
        "tail",
        "find",
        "grep",
        "git",
        "python",
        "python3",
        "pip",
        "uv",
        "ollama",
    }

    def __init__(self):
        self.permissions = (
            PermissionManager()
        )

    def run(self, command):

        command = command.strip()

        if not command:
            return (
                "No command supplied."
            )

        try:
            parts = shlex.split(
                command
            )
        except ValueError:
            return (
                "Invalid command syntax."
            )

        if not parts:
            return (
                "No command supplied."
            )

        first = parts[0]

        if (
            not ALLOW_SHELL
            and first
            not in self.SAFE_COMMANDS
        ):

            return (
                "Shell execution of this "
                "command is disabled."
            )

        if (
            self.permissions
            .requires_confirmation(
                command
            )
        ):

            if not self.permissions.confirm(
                "Execute Linux command:\n"
                + command
            ):
                return (
                    "Command cancelled."
                )

        try:

            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30,
            )

            output = (
                result.stdout
                or result.stderr
            )

            return output.strip()

        except Exception as error:

            return (
                f"Command failed: "
                f"{error}"
            )
