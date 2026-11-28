import subprocess
from datetime import datetime
from pathlib import Path

from config import (
    SCREENSHOTS_DIR,
)


class ScreenshotTool:

    def capture(self):

        filename = (
            datetime.now().strftime(
                "pinky-%Y%m%d-%H%M%S.png"
            )
        )

        path = (
            Path(SCREENSHOTS_DIR)
            / filename
        )

        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        commands = [
            [
                "gnome-screenshot",
                "-f",
                str(path),
            ],
            [
                "import",
                str(path),
            ],
        ]

        for command in commands:

            try:

                subprocess.run(
                    command,
                    check=True,
                    timeout=15,
                )

                return str(path)

            except Exception:
                continue

        return (
            "Screenshot utility "
            "is unavailable."
        )
