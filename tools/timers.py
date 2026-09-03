import threading
import time


class TimerTool:

    def __init__(self):
        self.timers = []

    def create(
        self,
        seconds,
        message,
    ):

        def worker():

            time.sleep(
                seconds
            )

            print("")
            print(
                "⏰ PINKY TIMER: "
                f"{message}"
            )

        thread = threading.Thread(
            target=worker,
            daemon=True,
        )

        thread.start()

        self.timers.append(
            thread
        )

        return (
            f"Timer set for "
            f"{seconds} seconds."
        )
