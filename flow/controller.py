"""
Pinky Flow controller: state machine orchestrating capture → STT → insert pipeline.

States: idle → recording → processing → inserting → idle
Hotkey/button controls: Start/Stop/Cancel/Toggle
Watchdog: 120s hard limit on recording (built into AudioCapture).
Endpointer: manual stop (no auto-timeout on silence by default).
"""

import threading
from enum import Enum
from typing import Optional, Callable

import numpy as np

from config import (
    INPUT_DEVICE,
    SAMPLE_RATE,
    CHANNELS,
    CHUNK_SIZE,
    MAX_RECORDING_SECONDS,
    ENDPOINTING_SILENCE_AFTER_SPEECH,
    NO_SPEECH_TIMEOUT,
    WHISPER_MODEL,
    WHISPER_COMPUTE_TYPE,
    WHISPER_LANGUAGE,
    WHISPER_BEAM_SIZE,
    VOCABULARY_PATH,
    REPLACEMENTS_PATH,
    SNIPPETS_PATH,
    FUZZY_MATCH_THRESHOLD,
)

from flow.audio.capture import AudioCapture, MicrophoneError, refresh_devices
from flow.audio.vad import Endpointer, trim_silence
from flow.hardware import scan as scan_hardware
from flow.stt.selector import STTSelector, default_failures_path
from flow.vocabulary import load_vocabulary, load_vocabulary_list
from flow.replacements import load_replacements
from flow.snippets import load_snippets
from flow.settings import SettingsStore
from flow.text.engine import TextEngine
from flow.text.model import Result
from flow.models.manager import get_active_model_path


class State(Enum):
    IDLE = "idle"
    RECORDING = "recording"
    PROCESSING = "processing"
    INSERTING = "inserting"


class FlowController:
    """
    Orchestrates the dictation pipeline: record audio → detect end-of-speech
    → transcribe.

    State machine: idle → recording → processing → inserting → idle
    """

    def __init__(
        self,
        on_state_changed: Optional[Callable] = None,
        on_error: Optional[Callable] = None,
        on_transcript: Optional[Callable] = None,
        run_on_main: Optional[Callable] = None,
        run_in_background: Optional[Callable] = None,
    ):
        """
        Args:
            on_state_changed: callback(old_state, new_state) for UI updates
            on_error: callback(error_msg) for error display
            on_transcript: callback(text) when transcription completes
            run_on_main: run_on_main(fn, *args) schedules fn on the owner's
                thread (the service passes GLib.idle_add); auto-stops come
                from the capture watchdog thread. Default: call directly.
            run_in_background: run_in_background(fn, *args) runs the slow
                part (model load, STT, formatting) off the owner's thread,
                so the service stays responsive and Cancel works while
                transcribing. Default: call directly (synchronous).
        """
        self.state = State.IDLE
        self.on_state_changed = on_state_changed or (lambda old, new: None)
        self.on_error = on_error or (lambda msg: None)
        self.on_transcript = on_transcript or (lambda text: None)
        self._run_on_main = run_on_main or (lambda fn, *args: fn(*args))
        self._run_in_background = run_in_background or (lambda fn, *args: fn(*args))
        self._preload_model = run_in_background is not None  # only when it can't block the caller
        # Each transcription gets a job number; Cancel (or a newer job) bumps
        # it, so a result that arrives late is dropped instead of delivered.
        self._job = 0
        self._stt_lock = threading.Lock()  # one model load/transcription at a time

        self._capture: Optional[AudioCapture] = None
        self._selector: Optional[STTSelector] = None
        self._load_word_files()
        self.settings = SettingsStore()
        self._engine = None
        self._engine_settings = None
        # The last dictation's raw and formatted text, in memory only, for
        # "paste original instead" (flow/service.py).
        self.last_result: Optional[Result] = None

    @staticmethod
    def _files_stamp():
        stamps = []
        for path in (VOCABULARY_PATH, REPLACEMENTS_PATH, SNIPPETS_PATH):
            try:
                stat = path.stat()
                stamps.append((stat.st_mtime_ns, stat.st_size))
            except OSError:
                stamps.append(None)
        return tuple(stamps)

    def _load_word_files(self) -> None:
        self._files = self._files_stamp()
        self._vocabulary_list = load_vocabulary_list(VOCABULARY_PATH)
        self._vocabulary = " ".join(self._vocabulary_list)
        self._replacements = load_replacements(REPLACEMENTS_PATH)
        self._snippets = load_snippets(SNIPPETS_PATH)

    def engine(self) -> TextEngine:
        """The text engine for the current settings and word files; rebuilt
        only when one of them changed, so edits apply on the next dictation."""
        settings = self.settings.current()
        files_changed = self._files_stamp() != self._files
        if files_changed:
            self._load_word_files()
        if self._engine is None or files_changed or settings is not self._engine_settings:
            self._engine = TextEngine.from_settings(
                settings,
                replacements=self._replacements,
                vocabulary=self._vocabulary_list,
                fuzzy_threshold=FUZZY_MATCH_THRESHOLD,
                language=settings["language"],
                snippets=self._snippets,
            )
            self._engine_settings = settings
        return self._engine

    def _set_state(self, new_state: State):
        """Transition to new state and notify listeners."""
        if self.state != new_state:
            old = self.state
            self.state = new_state
            self.on_state_changed(old, new_state)

    def start(self):
        """Begin recording."""
        if self.state != State.IDLE:
            self.on_error(f"Can't start: already {self.state.value}")
            return False

        self._set_state(State.RECORDING)

        endpointer = Endpointer(
            silence_seconds=ENDPOINTING_SILENCE_AFTER_SPEECH or MAX_RECORDING_SECONDS,
            no_speech_seconds=NO_SPEECH_TIMEOUT,
        )

        chosen = self.settings.current()["input_device"] or INPUT_DEVICE
        try:
            self._open_capture(chosen, endpointer)
        except MicrophoneError as error:
            if chosen is None:
                self.on_error(f"Mic error: {error}")
                self._set_state(State.IDLE)
                return False
            refresh_devices()  # it may have been plugged in after the service started
            try:
                self._open_capture(chosen, endpointer)
            except MicrophoneError:
                try:
                    self._open_capture(None, endpointer)
                except MicrophoneError as default_error:
                    self.on_error(f"Mic error: {error}; the system default failed too: {default_error}")
                    self._set_state(State.IDLE)
                    return False
                self.on_error(f"Microphone {chosen!r} is not connected - using the system default")

        if self._preload_model and self._selector is None:
            # Load the model while the user speaks, not after they stop.
            # Lazily, so an idle service holds no model in memory.
            self._run_in_background(self._load_quietly)
        return True

    def _open_capture(self, device, endpointer) -> None:
        capture = AudioCapture(
            device=device,
            sample_rate=SAMPLE_RATE,
            channels=CHANNELS,
            blocksize=CHUNK_SIZE,
            max_seconds=MAX_RECORDING_SECONDS,
            endpointer=endpointer,
            on_auto_stop=lambda reason: self._run_on_main(self._auto_stopped, reason, capture),
        )
        self._capture = capture
        capture.start()

    def _load_quietly(self) -> None:
        with self._stt_lock:
            if self._selector is None:
                try:
                    self._selector = self._load_backend()
                except Exception as error:  # reported by the transcription that needs it
                    print(f"Model preload failed ({error})")

    def stop(self):
        """Finish recording and move to processing."""
        if self.state != State.RECORDING or self._capture is None:
            return False

        # Get audio and close mic
        audio = self._capture.stop()

        # Trim silence (keep only speech)
        audio = trim_silence(audio)

        if audio is None:
            self.on_error("No speech detected")
            self._set_state(State.IDLE)
            return False

        self._set_state(State.PROCESSING)
        self._job += 1
        self._run_in_background(self._background_job, self._job, audio)
        return True

    def _background_job(self, job: int, audio: np.ndarray) -> None:
        self._run_on_main(self._finish_job, job, *self._work(audio))

    _AUTO_STOP_MESSAGES = {
        AudioCapture.DISCONNECTED: "Microphone disconnected - transcribing what was recorded",
        AudioCapture.MAX_DURATION: f"Reached the {MAX_RECORDING_SECONDS:.0f} s limit - transcribing",
    }

    def _auto_stopped(self, reason: str, capture) -> None:
        """The mic closed on its own (pause, limit, unplugged): transcribe what
        we have instead of sitting in RECORDING with a closed microphone."""
        if self.state != State.RECORDING or self._capture is not capture:
            return  # already stopped/cancelled by the user, or a newer recording
        message = self._AUTO_STOP_MESSAGES.get(reason)
        if message:
            self.on_error(message)
        self.stop()

    def cancel(self):
        """Discard recording and return to idle."""
        if self.state not in (State.RECORDING, State.PROCESSING):
            return False

        if self._capture:
            self._capture.cancel()

        self._job += 1  # a transcription still running is discarded when it lands
        self._set_state(State.IDLE)
        return True

    def read_level(self) -> float:
        """Mic level 0..1 for the indicator: -50 dBFS -> 0, -10 dBFS -> 1.
        Always 0 unless actually recording."""
        if self.state != State.RECORDING or self._capture is None:
            return 0.0
        rms = self._capture.read_level()
        if rms <= 0:
            return 0.0
        db = 20 * np.log10(rms)
        return float(min(1.0, max(0.0, (db + 50) / 40)))

    def toggle(self):
        """Start if idle, stop if recording."""
        if self.state == State.IDLE:
            return self.start()
        elif self.state == State.RECORDING:
            return self.stop()
        return False

    def finish(self):
        """Mark a completed INSERTING cycle done, returning to idle.

        on_transcript() hands text to the caller (FlowService) for
        delivery (typing, clipboard, or a review bubble) - the
        controller has no way to know when that external step is done,
        so it stays at INSERTING until the caller calls this. Without
        it, the state machine never leaves INSERTING and every toggle
        after the first dictation is silently ignored.
        """
        if self.state != State.INSERTING:
            return False
        self._set_state(State.IDLE)
        return True

    def _load_backend(self) -> STTSelector:
        """Never downloads: the service stays offline. Models are fetched
        only by an explicit user action (first-run wizard, `pinky-flow
        models download`); WHISPER_MODEL is used only if it is already in
        the local Hugging Face cache."""
        active_model_path = get_active_model_path()
        model = str(active_model_path) if active_model_path else WHISPER_MODEL
        selector = STTSelector(scan_hardware(), on_log=print, failures_path=default_failures_path())
        try:
            selector.select_and_load(
                model,
                config={
                    "compute_type": WHISPER_COMPUTE_TYPE,
                    "language": WHISPER_LANGUAGE,
                    "beam_size": WHISPER_BEAM_SIZE,
                    "hotwords": self._vocabulary,
                    "local_files_only": True,
                },
            )
        except Exception as error:
            raise RuntimeError(
                "no speech model installed - open Pinky Flow to choose one, "
                "or run: pinky-flow models download base.en"
            ) if active_model_path is None else error
        return selector

    def _work(self, audio: np.ndarray):
        """The slow part, safe on a worker thread: (Result, None) or
        (None, error). Touches no state the main thread reads."""
        with self._stt_lock:
            try:
                engine = self.engine()  # also re-reads edited word files
            except Exception as error:
                print(f"Text engine unavailable ({type(error).__name__})")
                engine = None
            try:
                if self._selector is None:
                    self._selector = self._load_backend()
                language = self.settings.current()["language"]
                raw = self._selector.backend.transcribe(audio, language=language,
                                                        hotwords=self._vocabulary)
            except Exception as error:
                return None, error
            try:
                if engine is None:
                    raise RuntimeError("no text engine")
                return engine.process(raw), None
            except Exception as error:  # never lose a dictation to formatting
                print(f"Text engine failed ({type(error).__name__}); delivering the raw transcript")
                return Result(raw or "", (raw or "").strip(), "fallback"), None

    def _finish_job(self, job: int, result: Optional[Result], error: Optional[Exception]):
        """On the owner's thread: deliver, unless cancelled meanwhile."""
        if job != self._job or self.state != State.PROCESSING:
            return None  # cancelled while transcribing: nothing is delivered
        if error is not None:
            self.on_error(f"Transcription error: {error}")
            self._set_state(State.IDLE)
            return None
        self.last_result = result
        self._set_state(State.INSERTING)
        self.on_transcript(result.final)
        return result.final

    def _transcribe(self, audio: np.ndarray):
        """Synchronous transcription. Lazily scans hardware and selects
        the best working backend on first use (see flow/stt/selector.py).
        A model picked via the Model Manager takes precedence over
        WHISPER_MODEL if it is active and downloaded."""
        self._job += 1
        return self._finish_job(self._job, *self._work(audio))
