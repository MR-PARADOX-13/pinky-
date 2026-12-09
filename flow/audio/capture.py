"""
Microphone capture for Pinky.

One AudioCapture records one utterance at a time:

    capture.start()   # opens the microphone
    audio = capture.stop()    # closes it, returns float32 samples (or None)
    capture.cancel()  # closes it, discards audio

The microphone is open only between start() and stop()/cancel().
A watchdog thread closes it on its own if the recording runs past
max_seconds, or if the device stops delivering audio (unplugged,
PipeWire restarted). With an `endpointer` (flow.audio.vad.Endpointer)
it also closes when the speaker has finished, or never started.
Audio captured before that is kept for stop().
"""

import json
import subprocess
import threading
import time

import numpy as np
import sounddevice as sd


class MicrophoneError(RuntimeError):
    """No usable microphone, or it could not be opened."""


def list_input_devices():
    """Input devices PortAudio can open, without speaker loopback monitors."""

    try:
        devices = sd.query_devices()
        default_input = sd.default.device[0]
        host_apis = sd.query_hostapis()
    except Exception as error:
        raise MicrophoneError(
            f"Audio system unavailable: {error}"
        ) from error

    return [
        {
            "index": index,
            "name": device["name"],
            "host_api": host_apis[device["hostapi"]]["name"],
            "channels": device["max_input_channels"],
            "default_samplerate": device["default_samplerate"],
            "is_default": index == default_input,
        }
        for index, device in enumerate(devices)
        if device["max_input_channels"] > 0
        and not device["name"].endswith(".monitor")
    ]


def refresh_devices() -> None:
    """PortAudio lists devices once, at initialisation; re-scan so a
    microphone plugged in since then can be opened. Call only while no
    stream is open (sounddevice's private API, stable since 0.3)."""
    try:
        sd._terminate()
        sd._initialize()
    except Exception as error:
        print(f"Could not re-scan audio devices ({error})")


def _pipewire_sources() -> dict:
    """node.name -> human description of each PipeWire microphone, or {}."""
    try:
        dump = subprocess.run(["pw-dump"], capture_output=True, text=True, timeout=3, check=True).stdout
        objects = json.loads(dump)
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}
    sources = {}
    for obj in objects if isinstance(objects, list) else []:
        props = ((obj or {}).get("info") or {}).get("props") or {}
        if props.get("media.class") == "Audio/Source" and props.get("node.name"):
            sources[props["node.name"]] = props.get("node.description") or props["node.name"]
    return sources


def list_microphones(devices=None, sources=None):
    """[(value to store, label to show)] for a microphone picker.

    With PipeWire, the real microphones by their desktop names (stored by
    node name, which survives replugging). Otherwise every PortAudio input.
    """
    devices = list_input_devices() if devices is None else devices
    sources = _pipewire_sources() if sources is None else sources
    names = list(dict.fromkeys(device["name"] for device in devices))
    friendly = [(name, sources[name]) for name in names if name in sources]
    return friendly or [(name, name) for name in names]


class AudioCapture:

    # Stop reasons, readable after stop()/cancel().
    USER = "user"
    CANCELLED = "cancelled"
    MAX_DURATION = "max_duration"
    DISCONNECTED = "disconnected"
    END_OF_SPEECH = "end_of_speech"
    NO_SPEECH = "no_speech"

    def __init__(
        self,
        device=None,
        sample_rate=16000,
        channels=1,
        blocksize=512,
        max_seconds=120.0,
        stall_seconds=2.0,
        poll_seconds=0.1,
        endpointer=None,
        on_auto_stop=None,
    ):
        # device: None = system default, an index, or a name substring (names survive replugging, indices don't).
        self.device = device
        self.sample_rate = sample_rate
        self.channels = channels
        self.blocksize = blocksize
        self.max_seconds = max_seconds
        self.stall_seconds = stall_seconds
        self.poll_seconds = poll_seconds
        self.endpointer = endpointer
        # Called with the stop reason (from the watchdog thread) whenever the
        # mic closes on its own: max duration, disconnect, end/no speech.
        self.on_auto_stop = on_auto_stop

        self.stop_reason = None
        self.overflows = 0
        self._level_peak = 0.0

        self._lock = threading.Lock()
        self._stream = None
        self._chunks = []
        self._fed = 0
        self._started_at = 0.0
        self._last_chunk_at = 0.0

    @property
    def recording(self):
        return self._stream is not None

    def start(self):

        with self._lock:

            if self._stream is not None:
                raise MicrophoneError("Already recording.")

            self._chunks = []
            self._fed = 0
            self.stop_reason = None
            self.overflows = 0
            self._started_at = self._last_chunk_at = time.monotonic()

            stream = None

            try:
                stream = sd.InputStream(
                    device=self.device,
                    samplerate=self.sample_rate,
                    channels=self.channels,
                    dtype="float32",
                    blocksize=self.blocksize,
                    callback=self._callback,
                )
                stream.start()

            except Exception as error:

                if stream is not None:
                    stream.close()

                name = (
                    "default microphone"
                    if self.device is None
                    else f"microphone {self.device!r}"
                )

                raise MicrophoneError(
                    f"Could not open {name}: {error}"
                ) from error

            self._stream = stream

        if self.endpointer is not None:
            self.endpointer.reset()

        threading.Thread(
            target=self._watch,
            args=(stream,),
            daemon=True,
        ).start()

    def stop(self):
        """Close the microphone and return the recorded samples, or None if nothing was captured."""

        with self._lock:

            if self._stream is not None:
                self._close(self.USER)

            chunks, self._chunks = self._chunks, []

        if not chunks:
            return None

        audio = np.concatenate(chunks)

        return audio[:, 0] if self.channels == 1 else audio

    def cancel(self):

        with self._lock:

            if self._stream is not None:
                self._close(self.CANCELLED)

            self._chunks = []

    def duration(self, audio):

        if audio is None:
            return 0.0

        return len(audio) / self.sample_rate

    # --------------------------------------------------------
    # INTERNAL
    # --------------------------------------------------------

    def _callback(self, indata, frames, time_info, status):

        if status.input_overflow:
            self.overflows += 1

        self._chunks.append(indata.copy())
        self._last_chunk_at = time.monotonic()
        rms = float(np.sqrt(np.mean(np.square(indata))))
        if rms > self._level_peak:
            self._level_peak = rms

    def read_level(self):
        """Loudest block RMS (0..1 full scale) since the last call, then reset.
        A number only, for the recording indicator; no audio leaves here."""

        level, self._level_peak = self._level_peak, 0.0
        return level

    def _close(self, reason):
        # Caller holds self._lock.

        try:
            self._stream.close()
        except Exception:
            pass  # A vanished device can fail to close; the stream is unusable either way.

        self._stream = None
        self.stop_reason = reason

    def _watch(self, stream):

        reason = self._watch_until_closed(stream)
        if reason is not None and self.on_auto_stop is not None:
            self.on_auto_stop(reason)

    def _watch_until_closed(self, stream):
        """Returns the auto-stop reason, or None if stop()/cancel() closed it."""

        while True:

            time.sleep(self.poll_seconds)

            with self._lock:

                if self._stream is not stream:
                    return None

                now = time.monotonic()

                if now - self._started_at >= self.max_seconds:
                    self._close(self.MAX_DURATION)
                    return self.MAX_DURATION

                if (
                    not stream.active
                    or now - self._last_chunk_at >= self.stall_seconds
                ):
                    self._close(self.DISCONNECTED)
                    return self.DISCONNECTED

                new_chunks = self._chunks[self._fed:]
                self._fed += len(new_chunks)

            # VAD runs outside the lock (and never in the audio callback) so it can't stall capture.
            if self.endpointer is None or not new_chunks:
                continue

            verdict = self.endpointer.feed(
                np.concatenate(new_chunks)[:, 0]
            )

            if verdict is None:
                continue

            with self._lock:

                if self._stream is not stream:
                    return None
                self._close(verdict)
                return verdict
