import shutil
import subprocess


class ClipboardTool:

    def read(self):

        try:

            if shutil.which(
                "wl-paste"
            ):

                return subprocess.check_output(
                    ["wl-paste"],
                    text=True,
                    timeout=5,
                ).strip()

            if shutil.which(
                "xclip"
            ):

                return subprocess.check_output(
                    [
                        "xclip",
                        "-selection",
                        "clipboard",
                        "-o",
                    ],
                    text=True,
                    timeout=5,
                ).strip()

            return (
                "Clipboard utility "
                "not found."
            )

        except Exception as error:

            return (
                f"Clipboard error: "
                f"{error}"
            )

    def write(self, text):

        try:

            if shutil.which(
                "wl-copy"
            ):

                subprocess.run(
                    ["wl-copy"],
                    input=text,
                    text=True,
                    check=True,
                )

                return True

            if shutil.which(
                "xclip"
            ):

                subprocess.run(
                    [
                        "xclip",
                        "-selection",
                        "clipboard",
                    ],
                    input=text,
                    text=True,
                    check=True,
                )

                return True

            return False

        except Exception:
            return False
