import queue

import numpy as np
import sounddevice as sd

from config import (
    SAMPLE_RATE,
    CHANNELS,
    CHUNK_SIZE,
)


class VoiceListener:

    def __init__(self):
        self.recording = False
        self.audio_queue = queue.Queue()

    def _callback(
        self,
        indata,
        frames,
        time_info,
        status,
    ):
        if status:
            print(
                f"🎤 Microphone: {status}"
            )

        if self.recording:
            self.audio_queue.put(
                indata.copy()
            )

    def _clear_queue(self):
        while not self.audio_queue.empty():
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break

    def record(self):

        self._clear_queue()

        self.recording = True

        print("")
        print("🎤 PINKY LISTENING...")
        print("Speak now.")
        print("Press ENTER to stop.")

        try:

            with sd.InputStream(
                samplerate=SAMPLE_RATE,
                channels=CHANNELS,
                dtype="float32",
                blocksize=CHUNK_SIZE,
                callback=self._callback,
            ):
                input()

        finally:
            self.recording = False

        chunks = []

        while not self.audio_queue.empty():

            try:
                chunk = (
                    self.audio_queue
                    .get_nowait()
                )

                chunks.append(
                    np.squeeze(chunk)
                )

            except queue.Empty:
                break

        if not chunks:
            return None

        return np.concatenate(
            chunks
        )

    @staticmethod
    def duration(audio):

        if audio is None:
            return 0.0

        return (
            len(audio)
            / SAMPLE_RATE
        )
