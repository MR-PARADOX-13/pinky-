from core.database import (
    Database,
)


class NoteTool:

    def __init__(self):
        self.db = Database()

    def add(
        self,
        title,
        content,
    ):

        self.db.add_note(
            title,
            content,
        )

        return (
            f"Note saved: {title}"
        )

    def list(self):

        notes = (
            self.db.list_notes()
        )

        if not notes:
            return (
                "There are no notes."
            )

        output = []

        for note_id, title, content in notes:

            output.append(
                f"{note_id}. "
                f"{title}: "
                f"{content}"
            )

        return "\n".join(
            output
        )
