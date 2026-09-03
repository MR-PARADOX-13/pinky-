from datetime import datetime


class DateTimeTool:

    def now(self):

        current = datetime.now()

        return {
            "date":
                current.strftime(
                    "%A, %d %B %Y"
                ),

            "time":
                current.strftime(
                    "%I:%M:%S %p"
                ),

            "iso":
                current.isoformat(),
        }

    def formatted(self):

        data = self.now()

        return (
            f"Today is "
            f"{data['date']}. "
            f"The current local time "
            f"is {data['time']}."
        )
