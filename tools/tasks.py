from core.database import (
    Database,
)


class TaskTool:

    def __init__(self):
        self.db = Database()

    def add(self, title):

        self.db.add_task(
            title
        )

        return (
            f"Task added: {title}"
        )

    def list(self):

        tasks = (
            self.db.list_tasks()
        )

        if not tasks:
            return (
                "You have no tasks."
            )

        output = []

        for task_id, title, status in tasks:

            output.append(
                f"{task_id}. "
                f"{title} "
                f"({status})"
            )

        return "\n".join(
            output
        )

    def complete(
        self,
        task_id,
    ):

        self.db.complete_task(
            task_id
        )

        return (
            f"Task {task_id} "
            "marked completed."
        )
