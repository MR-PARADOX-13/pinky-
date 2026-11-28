"""
Pinky Flow controller: state machine orchestrating capture → STT → insert pipeline.

States: idle → recording → processing → inserting → idle
Hotkey/button controls: Start/Stop/Cancel/Toggle
Watchdog: 120s hard limit on recording (built into AudioCapture).
Endpointer: manual stop (no auto-timeout on silence by default).
"""

import sys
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
    SMART_CLEANUP_ENABLED,
    SMART_CLEANUP_MODEL,
    SMART_CLEANUP_HOST,
    SMART_CLEANUP_TIMEOUT,
)

from flow.audio.capture import AudioCapture, MicrophoneError
from flow.audio.vad import Endpointer, trim_silence
from flow.hardware import scan as scan_hardware
from flow.stt.selector import STTSelector
from flow.vocabulary import load_vocabulary, load_vocabulary_list
from flow.replacements import load_replacements, apply_replacements, fuzzy_correct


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
    ):
        """
        Args:
            on_state_changed: callback(old_state, new_state) for UI updates
            on_error: callback(error_msg) for error display
            on_transcript: callback(text) when transcription completes
        """
        self.state = State.IDLE
        self.on_state_changed = on_state_changed or (lambda old, new: None)
        self.on_error = on_error or (lambda msg: None)
        self.on_transcript = on_transcript or (lambda text: None)

        self._capture: Optional[AudioCapture] = None
        self._selector: Optional[STTSelector] = None
        self._vocabulary_list = load_vocabulary_list(VOCABULARY_PATH)
        self._vocabulary = " ".join(self._vocabulary_list)
        self._replacements = load_replacements(REPLACEMENTS_PATH)
        self._smart_cleanup = None  # lazy: only constructed if enabled and used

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

        # Create endpointer (manual stop, no silent auto-timeout)
        endpointer = Endpointer(
            silence_seconds=ENDPOINTING_SILENCE_AFTER_SPEECH or 10.0,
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
            )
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

    def cancel(self):
        """Discard recording and return to idle."""
        if self.state not in (State.RECORDING, State.PROCESSING):
            return False

        if self._capture:
            self._capture.cancel()

        self._set_state(State.IDLE)
        return True

    def toggle(self):
        """Start if idle, stop if recording."""
        if self.state == State.IDLE:
            return self.start()
        elif self.state == State.RECORDING:
            return self.stop()
        return False

    def _transcribe(self, audio: np.ndarray):
        """STT transcription (blocking). Lazily scans hardware and selects
        the best working backend on first use (see flow/stt/selector.py);
        WHISPER_MODEL in config.py is the explicit, user-overridable model
        size - recommend_model_size() is advisory only, surfaced by
        `pinky-flow diagnose`, never applied automatically here."""
        if self._selector is None:
            profile = scan_hardware()
            self._selector = STTSelector(profile, on_log=print)
            self._selector.select_and_load(
                WHISPER_MODEL,
                config={
                    "compute_type": WHISPER_COMPUTE_TYPE,
                    "language": WHISPER_LANGUAGE,
                    "beam_size": WHISPER_BEAM_SIZE,
                    "hotwords": self._vocabulary,
                },
            )

        try:
            text = self._selector.backend.transcribe(audio)
            text = apply_replacements(text, self._replacements)
            if FUZZY_MATCH_THRESHOLD is not None:
                text = fuzzy_correct(text, self._vocabulary_list, threshold=FUZZY_MATCH_THRESHOLD)
            if SMART_CLEANUP_ENABLED:
                text = self._smart_clean(text)
            self._set_state(State.INSERTING)
            self.on_transcript(text)
            return text
        except Exception as e:
            self.on_error(f"Transcription error: {e}")
            self._set_state(State.IDLE)
            return None

    def _smart_clean(self, text):
        """Mode 2 (flow/text/smart.py): optional, off by default. Any
        failure already falls back to `text` unchanged inside clean()
        itself, so this is just construction - never let a problem here
        break transcription, which is why this is wrapped again."""
        try:
            if self._smart_cleanup is None:
                from flow.text.smart import SmartCleanup
                self._smart_cleanup = SmartCleanup(
                    model=SMART_CLEANUP_MODEL,
                    host=SMART_CLEANUP_HOST,
                    timeout=SMART_CLEANUP_TIMEOUT,
                )
            return self._smart_cleanup.clean(text)
        except Exception as e:
            print(f"Smart cleanup setup failed ({e}); using transcript as-is", file=sys.stderr)
            return text
