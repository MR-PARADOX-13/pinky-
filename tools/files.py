from pathlib import Path

from config import (
    BASE_DIR,
    DOCUMENTS_DIR,
)


class FileTool:

    TEXT_EXTENSIONS = {
        ".txt",
        ".md",
        ".py",
        ".js",
        ".ts",
        ".tsx",
        ".jsx",
        ".json",
        ".yaml",
        ".yml",
        ".csv",
        ".html",
        ".css",
        ".xml",
        ".ini",
        ".cfg",
        ".log",
        ".sh",
        ".c",
        ".cpp",
        ".h",
        ".hpp",
        ".java",
        ".sql",
    }

    def search(self, query):

        query = query.lower().strip()

        if not query:
            return []

        results = []
        seen = set()

        roots = [
            DOCUMENTS_DIR,
            BASE_DIR,
        ]

        for root in roots:

            if not root.exists():
                continue

            for path in root.rglob("*"):

                if not path.is_file():
                    continue

                if path in seen:
                    continue

                seen.add(path)

                try:

                    if query in (
                        path.name.lower()
                    ):
                        results.append(
                            str(path)
                        )
                        continue

                    if (
                        path.suffix.lower()
                        not in self.TEXT_EXTENSIONS
                    ):
                        continue

                    if (
                        path.stat().st_size
                        > 5_000_000
                    ):
                        continue

                    text = path.read_text(
                        errors="ignore"
                    )

                    if query in (
                        text.lower()
                    ):
                        results.append(
                            str(path)
                        )

                except Exception:
                    continue

                if len(results) >= 20:
                    return results

        return results

    def read(self, path):

        path = Path(
            path
        ).expanduser()

        if not path.exists():
            return (
                "File does not exist."
            )

        if not path.is_file():
            return (
                "That path is not a file."
            )

        try:

            return path.read_text(
                errors="ignore"
            )[:30000]

        except Exception as error:

            return (
                f"Could not read file: "
                f"{error}"
            )
