from pathlib import Path

from config import (
    DATA_DIR,
)


class CameraTool:

    def __init__(self):

        try:

            import cv2

            self.cv2 = cv2
            self.available = True

        except Exception:

            self.cv2 = None
            self.available = False

    def capture(
        self,
        camera_index=0,
    ):

        if not self.available:
            return (
                "OpenCV is unavailable."
            )

        camera = (
            self.cv2.VideoCapture(
                camera_index
            )
        )

        if not camera.isOpened():

            return (
                "Camera could not "
                "be opened."
            )

        success, frame = (
            camera.read()
        )

        camera.release()

        if not success:

            return (
                "Could not capture "
                "camera frame."
            )

        path = (
            Path(DATA_DIR)
            / "camera_capture.jpg"
        )

        self.cv2.imwrite(
            str(path),
            frame,
        )

        return str(path)
