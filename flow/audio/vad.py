"""
Voice activity detection for Pinky, using the Silero VAD ONNX model that
ships inside faster-whisper (no torch, no extra download).

Two tools:

    trim_silence(audio)    after recording: keep only speech (plus padding),
                           or None if nobody spoke, so Whisper never sees pure
                           silence/noise (where it hallucinates text).

    Endpointer.feed(chunk) during recording: says when the speaker has
                           finished (silence after speech) or never started.

Audio is 16 kHz mono float32, the format AudioCapture produces.
"""

import numpy as np
from faster_whisper.vad import VadOptions, get_speech_timestamps, get_vad_model

SAMPLE_RATE = 16000

# Silero processes 512-sample windows, each prefixed by the previous window's last 64 samples.
_WINDOW = 512
_CONTEXT = 64


def trim_silence(
    audio,
    threshold=0.5,
    pad_ms=300,
    min_speech_ms=250,
    min_silence_ms=500,
):
    """
    Return only the speech parts of `audio`, each padded by `pad_ms` so the
    first and last words aren't clipped. Pauses shorter than
    min_silence_ms + 2*pad_ms are kept as they are; longer pauses shrink to
    2*pad_ms. Returns None when no speech is found.
    """

    if audio is None or len(audio) == 0:
        return None

    audio = np.asarray(audio, dtype=np.float32).reshape(-1)

    segments = get_speech_timestamps(
        audio,
        VadOptions(
            threshold=threshold,
            min_speech_duration_ms=min_speech_ms,
            min_silence_duration_ms=min_silence_ms,
            speech_pad_ms=pad_ms,
        ),
        sampling_rate=SAMPLE_RATE,
    )

    if not segments:
        return None

    return np.concatenate(
        [audio[s["start"]:s["end"]] for s in segments]
    )


class Endpointer:
    """
    Streaming end-of-speech detector. Feed it audio as it is recorded;
    feed() returns:

        None              keep recording
        END_OF_SPEECH     speech happened, then `silence_seconds` of silence
        NO_SPEECH         `no_speech_seconds` passed without any speech

    Hysteresis like Silero's own: speech starts at prob >= threshold,
    silence counts only while prob < neg_threshold, so a word that dips
    briefly doesn't start the silence timer.
    """

    END_OF_SPEECH = "end_of_speech"
    NO_SPEECH = "no_speech"

    def __init__(
        self,
        silence_seconds=1.0,
        no_speech_seconds=None,
        threshold=0.5,
        neg_threshold=None,
    ):
        self.silence_seconds = silence_seconds
        self.no_speech_seconds = no_speech_seconds
        self.threshold = threshold
        self.neg_threshold = (
            max(threshold - 0.15, 0.01)
            if neg_threshold is None
            else neg_threshold
        )

        self._model = get_vad_model()
        self.reset()

    def reset(self):

        self.speech_started = False
        self.samples_seen = 0
        self.silence_samples = 0

        self._pending = np.zeros(0, dtype=np.float32)
        self._context = np.zeros(_CONTEXT, dtype=np.float32)
        self._h = np.zeros((1, 1, 128), dtype=np.float32)
        self._c = np.zeros((1, 1, 128), dtype=np.float32)

    def feed(self, samples):

        for prob in self.probabilities(samples):

            self.samples_seen += _WINDOW

            if prob >= self.threshold:
                self.speech_started = True
                self.silence_samples = 0

            elif self.speech_started and prob < self.neg_threshold:
                self.silence_samples += _WINDOW

                if self.silence_samples >= self.silence_seconds * SAMPLE_RATE:
                    return self.END_OF_SPEECH

            if (
                not self.speech_started
                and self.no_speech_seconds is not None
                and self.samples_seen >= self.no_speech_seconds * SAMPLE_RATE
            ):
                return self.NO_SPEECH

        return None

    def probabilities(self, samples):
        """Speech probability for each complete 512-sample window received so far."""

        self._pending = np.concatenate(
            [self._pending, np.asarray(samples, dtype=np.float32).reshape(-1)]
        )

        usable = len(self._pending) // _WINDOW * _WINDOW

        if usable == 0:
            return np.zeros(0, dtype=np.float32)

        windows = self._pending[:usable].reshape(-1, _WINDOW)
        self._pending = self._pending[usable:]

        contexts = np.concatenate(
            [self._context[None, :], windows[:-1, -_CONTEXT:]]
        )
        self._context = windows[-1, -_CONTEXT:].copy()

        # Same inputs/state handling as faster_whisper.vad.SileroVADModel.__call__, but state is kept between calls.
        probs, self._h, self._c = self._model.session.run(
            None,
            {
                "input": np.concatenate([contexts, windows], axis=1),
                "h": self._h,
                "c": self._c,
            },
        )

        return probs.reshape(-1)
