"""
Pinky Flow controller: state machine orchestrating capture → STT → insert pipeline.

States: idle → recording → processing → inserting → idle
Hotkey/button controls: Start/Stop/Cancel/Toggle
Watchdog: 120s hard limit on recording (built into AudioCapture).
Endpointer: manual stop (no auto-timeout on silence by default).
"""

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
    FUZZY_MATCH_THRESHOLD,
)

from flow.audio.capture import AudioCapture, MicrophoneError
from flow.audio.vad import Endpointer, trim_silence
from flow.hardware import scan as scan_hardware
from flow.stt.selector import STTSelector
from flow.vocabulary import load_vocabulary, load_vocabulary_list
from flow.replacements import load_replacements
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
    ):
        """
        Args:
            on_state_changed: callback(old_state, new_state) for UI updates
            on_error: callback(error_msg) for error display
            on_transcript: callback(text) when transcription completes
            run_on_main: run_on_main(fn, *args) schedules fn on the owner's
                thread (the service passes GLib.idle_add); auto-stops come
                from the capture watchdog thread. Default: call directly.
        """
        self.state = State.IDLE
        self.on_state_changed = on_state_changed or (lambda old, new: None)
        self.on_error = on_error or (lambda msg: None)
        self.on_transcript = on_transcript or (lambda text: None)
        self._run_on_main = run_on_main or (lambda fn, *args: fn(*args))

        self._capture: Optional[AudioCapture] = None
        self._selector: Optional[STTSelector] = None
        self._vocabulary_list = load_vocabulary_list(VOCABULARY_PATH)
        self._vocabulary = " ".join(self._vocabulary_list)
        self._replacements = load_replacements(REPLACEMENTS_PATH)
        self.settings = SettingsStore()
        self._engine = None
        self._engine_settings = None
        # The last dictation's raw and formatted text, in memory only, for
        # "paste original instead" (flow/service.py).
        self.last_result: Optional[Result] = None

    def engine(self) -> TextEngine:
        """The text engine for the current settings; rebuilt only when the
        settings file changed, so Preferences apply on the next dictation."""
        settings = self.settings.current()
        if self._engine is None or settings is not self._engine_settings:
            self._engine = TextEngine.from_settings(
                settings,
                replacements=self._replacements,
                vocabulary=self._vocabulary_list,
                fuzzy_threshold=FUZZY_MATCH_THRESHOLD,
                language=WHISPER_LANGUAGE,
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

        # Create capture with endpointer for auto-stop on speech end
        try:
            self._capture = AudioCapture(
                device=INPUT_DEVICE,
                sample_rate=SAMPLE_RATE,
                channels=CHANNELS,
                blocksize=CHUNK_SIZE,
                max_seconds=MAX_RECORDING_SECONDS,
                endpointer=endpointer,
                on_auto_stop=lambda reason: self._run_on_main(self._auto_stopped, reason, capture),
            )
            capture = self._capture
            self._capture.start()
        except MicrophoneError as e:
            self.on_error(f"Mic error: {e}")
            self._set_state(State.IDLE)
            return False

        return True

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
        self._transcribe(audio)
        return True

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
        selector = STTSelector(scan_hardware(), on_log=print)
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

    def _transcribe(self, audio: np.ndarray):
        """STT transcription (blocking). Lazily scans hardware and selects
        the best working backend on first use (see flow/stt/selector.py);
        WHISPER_MODEL in config.py is the explicit, user-overridable model
        size - recommend_model_size() is advisory only, surfaced by
        `pinky-flow diagnose`, never applied automatically here. A model
        picked via the Model Manager (flow/models/manager.py, Phase 12)
        takes precedence over WHISPER_MODEL if one is active and actually
        downloaded; otherwise this is unchanged from before Phase 12."""
        try:
            if self._selector is None:
                self._selector = self._load_backend()
            raw = self._selector.backend.transcribe(audio)
            try:
                self.last_result = self.engine().process(raw)
            except Exception as error:  # never lose a dictation to formatting
                print(f"Text engine failed ({type(error).__name__}); delivering the raw transcript")
                self.last_result = Result(raw or "", (raw or "").strip(), "fallback")
            text = self.last_result.final
            self._set_state(State.INSERTING)
            self.on_transcript(text)
            return text
        except Exception as e:
            self.on_error(f"Transcription error: {e}")
            self._set_state(State.IDLE)
            return None
