"""Tests for FlowController state machine."""

import numpy as np
import pytest
from unittest.mock import Mock, patch, MagicMock

from flow.controller import FlowController, State
from flow.audio.capture import MicrophoneError


def test_controller_starts_in_idle():
    controller = FlowController()
    assert controller.state == State.IDLE


def test_controller_state_changed_callback():
    changes = []
    controller = FlowController(
        on_state_changed=lambda old, new: changes.append((old, new))
    )

    with patch("flow.controller.AudioCapture") as mock_capture_class:
        mock_capture = MagicMock()
        mock_capture_class.return_value = mock_capture

        controller.start()
        assert (State.IDLE, State.RECORDING) in changes


def test_start_transitions_idle_to_recording():
    controller = FlowController()

    with patch("flow.controller.AudioCapture") as mock_capture_class:
        mock_capture = MagicMock()
        mock_capture_class.return_value = mock_capture

        result = controller.start()
        assert result is True
        assert controller.state == State.RECORDING


def test_start_fails_if_already_recording():
    controller = FlowController()
    errors = []
    controller.on_error = lambda msg: errors.append(msg)

    with patch("flow.controller.AudioCapture") as mock_capture_class:
        mock_capture = MagicMock()
        mock_capture_class.return_value = mock_capture

        controller.start()
        result = controller.start()

        assert result is False
        assert "already recording" in errors[0].lower()


def test_start_handles_mic_error():
    controller = FlowController()
    errors = []
    controller.on_error = lambda msg: errors.append(msg)

    with patch("flow.controller.AudioCapture") as mock_capture_class:
        mock_capture_class.side_effect = MicrophoneError("No mic")

        result = controller.start()

        assert result is False
        assert controller.state == State.IDLE
        assert "Mic error" in errors[0]


def _mock_selector(mock_selector_class, transcript="hello"):
    """STTSelector.select_and_load() loads a backend onto .backend;
    _transcribe() then calls selector.backend.transcribe(audio)."""
    mock_selector = MagicMock()
    mock_backend = MagicMock()
    mock_backend.transcribe.return_value = transcript
    mock_selector.backend = mock_backend
    mock_selector_class.return_value = mock_selector
    return mock_selector, mock_backend


def test_stop_transitions_recording_to_processing():
    controller = FlowController()

    with patch("flow.controller.AudioCapture") as mock_capture_class:
        with patch("flow.controller.scan_hardware"), \
             patch("flow.controller.STTSelector") as mock_selector_class:
            _mock_selector(mock_selector_class, transcript="hello")

            mock_capture = MagicMock()
            mock_capture_class.return_value = mock_capture

            # Fake audio: some silence + speech
            fake_audio = np.concatenate([
                np.zeros(16000, dtype=np.float32),  # 1s silence
                np.random.normal(0, 0.1, 16000).astype(np.float32),  # 1s speech
            ])
            mock_capture.stop.return_value = fake_audio

            controller.start()
            with patch("flow.controller.trim_silence") as mock_trim:
                mock_trim.return_value = fake_audio[16000:]
                result = controller.stop()

            assert result is True
            assert controller.state == State.INSERTING
            mock_capture.stop.assert_called_once()


def test_stop_fails_if_not_recording():
    controller = FlowController()
    result = controller.stop()
    assert result is False


def test_stop_handles_no_speech():
    controller = FlowController()
    errors = []
    controller.on_error = lambda msg: errors.append(msg)

    with patch("flow.controller.AudioCapture") as mock_capture_class:
        with patch("flow.controller.trim_silence") as mock_trim:
            mock_capture = MagicMock()
            mock_capture_class.return_value = mock_capture
            mock_capture.stop.return_value = np.zeros(1000, dtype=np.float32)
            mock_trim.return_value = None  # No speech detected

            controller.start()
            result = controller.stop()

            assert result is False
            assert controller.state == State.IDLE
            assert "No speech" in errors[0]


def test_cancel_from_recording():
    controller = FlowController()

    with patch("flow.controller.AudioCapture") as mock_capture_class:
        mock_capture = MagicMock()
        mock_capture_class.return_value = mock_capture

        controller.start()
        assert controller.state == State.RECORDING

        result = controller.cancel()

        assert result is True
        assert controller.state == State.IDLE
        mock_capture.cancel.assert_called_once()


def test_cancel_fails_if_idle():
    controller = FlowController()
    result = controller.cancel()
    assert result is False


def test_finish_transitions_inserting_to_idle():
    controller = FlowController()
    controller.state = State.INSERTING

    result = controller.finish()

    assert result is True
    assert controller.state == State.IDLE


def test_finish_fails_if_not_inserting():
    controller = FlowController()
    result = controller.finish()
    assert result is False
    assert controller.state == State.IDLE


def test_toggle_works_again_after_finish():
    """Without finish(), state would stay stuck at INSERTING after the
    first dictation and every later toggle() would silently no-op."""
    controller = FlowController()

    with patch("flow.controller.AudioCapture") as mock_capture_class:
        with patch("flow.controller.scan_hardware"), \
             patch("flow.controller.STTSelector") as mock_selector_class:
            _mock_selector(mock_selector_class, transcript="hello")

            mock_capture = MagicMock()
            mock_capture_class.return_value = mock_capture
            fake_audio = np.random.normal(0, 0.1, 16000).astype(np.float32)
            mock_capture.stop.return_value = fake_audio

            controller.start()
            with patch("flow.controller.trim_silence") as mock_trim:
                mock_trim.return_value = fake_audio
                controller.stop()

            assert controller.state == State.INSERTING
            controller.finish()
            assert controller.state == State.IDLE

            result = controller.toggle()
            assert result is True
            assert controller.state == State.RECORDING


def test_toggle_starts_when_idle():
    controller = FlowController()

    with patch("flow.controller.AudioCapture") as mock_capture_class:
        mock_capture = MagicMock()
        mock_capture_class.return_value = mock_capture

        result = controller.toggle()

        assert result is True
        assert controller.state == State.RECORDING


def test_toggle_stops_when_recording():
    controller = FlowController()

    with patch("flow.controller.AudioCapture") as mock_capture_class:
        with patch("flow.controller.scan_hardware"), \
             patch("flow.controller.STTSelector") as mock_selector_class:
            _mock_selector(mock_selector_class, transcript="hello")

            mock_capture = MagicMock()
            mock_capture_class.return_value = mock_capture

            fake_audio = np.random.normal(0, 0.1, 16000).astype(np.float32)
            mock_capture.stop.return_value = fake_audio

            controller.start()

            with patch("flow.controller.trim_silence") as mock_trim:
                mock_trim.return_value = fake_audio
                result = controller.toggle()

            assert result is True
            assert controller.state == State.INSERTING


def test_transcript_callback():
    transcripts = []
    controller = FlowController(
        on_transcript=lambda text: transcripts.append(text)
    )

    with patch("flow.controller.AudioCapture") as mock_capture_class:
        with patch("flow.controller.scan_hardware"), \
             patch("flow.controller.STTSelector") as mock_selector_class:
            _mock_selector(mock_selector_class, transcript="hello world")

            mock_capture = MagicMock()
            mock_capture_class.return_value = mock_capture

            fake_audio = np.random.normal(0, 0.1, 16000).astype(np.float32)
            mock_capture.stop.return_value = fake_audio

            controller.start()

            with patch("flow.controller.trim_silence") as mock_trim:
                mock_trim.return_value = fake_audio
                controller.stop()

            # Phase 5's format_basic() capitalises and terminates
            # sentences (flow/text/basic.py), so the delivered text
            # isn't the backend's raw output verbatim.
            assert "Hello world." in transcripts


def test_transcript_passes_through_format_basic():
    """Regression: _transcribe() must run the STT/replacements/fuzzy
    output through format_basic() (flow/text/basic.py), not just the
    raw backend transcript."""
    transcripts = []
    controller = FlowController(on_transcript=lambda text: transcripts.append(text))

    with patch("flow.controller.AudioCapture") as mock_capture_class:
        with patch("flow.controller.scan_hardware"), \
             patch("flow.controller.STTSelector") as mock_selector_class:
            _mock_selector(mock_selector_class, transcript="the the cat sat")

            mock_capture = MagicMock()
            mock_capture_class.return_value = mock_capture
            fake_audio = np.random.normal(0, 0.1, 16000).astype(np.float32)
            mock_capture.stop.return_value = fake_audio

            controller.start()
            with patch("flow.controller.trim_silence", return_value=fake_audio):
                controller.stop()

            assert transcripts == ["The cat sat."]


def test_transcribe_scans_hardware_and_selects_backend_only_once():
    """The hardware scan + backend selection must be lazy and cached, not
    repeated per utterance (scanning + probing GPU takes real time)."""
    controller = FlowController()

    with patch("flow.controller.AudioCapture") as mock_capture_class:
        with patch("flow.controller.scan_hardware") as mock_scan, \
             patch("flow.controller.STTSelector") as mock_selector_class:
            mock_selector, _ = _mock_selector(mock_selector_class)

            mock_capture = MagicMock()
            mock_capture_class.return_value = mock_capture
            fake_audio = np.random.normal(0, 0.1, 16000).astype(np.float32)
            mock_capture.stop.return_value = fake_audio

            with patch("flow.controller.trim_silence", return_value=fake_audio):
                controller.start()
                controller.stop()
                controller.start()
                controller.stop()

            mock_scan.assert_called_once()
            mock_selector.select_and_load.assert_called_once()


def test_model_load_failure_returns_to_idle_with_a_clear_error():
    # Used to leave the state at PROCESSING forever, ignoring every later toggle.
    errors = []
    controller = FlowController(on_error=errors.append)
    controller.state = State.PROCESSING
    with patch("flow.controller.scan_hardware"), \
         patch("flow.controller.get_active_model_path", return_value=None), \
         patch("flow.controller.STTSelector") as selector_class:
        selector_class.return_value.select_and_load.side_effect = RuntimeError("not cached")
        assert controller._transcribe(np.zeros(16000, dtype=np.float32)) is None
    assert controller.state == State.IDLE
    assert "no speech model installed" in errors[0]
    assert controller._selector is None  # retried after the user installs a model


def test_backend_is_always_loaded_offline():
    controller = FlowController()
    with patch("flow.controller.scan_hardware"), \
         patch("flow.controller.get_active_model_path", return_value=None), \
         patch("flow.controller.STTSelector") as selector_class:
        controller._load_backend()
    config = selector_class.return_value.select_and_load.call_args.kwargs["config"]
    assert config["local_files_only"] is True


def _recording_controller(errors, transcripts=None):
    controller = FlowController(on_error=errors.append)
    capture = MagicMock()
    controller._capture = capture
    controller.state = State.RECORDING
    return controller, capture


def test_mic_disconnect_mid_recording_transcribes_what_was_captured():
    from flow.audio.capture import AudioCapture

    errors = []
    controller, capture = _recording_controller(errors)
    with patch.object(controller, "stop") as stop:
        controller._auto_stopped(AudioCapture.DISCONNECTED, capture)
    stop.assert_called_once()
    assert "disconnected" in errors[0].lower()


def test_auto_stop_from_a_stale_capture_is_ignored():
    from flow.audio.capture import AudioCapture

    errors = []
    controller, _ = _recording_controller(errors)
    with patch.object(controller, "stop") as stop:
        controller._auto_stopped(AudioCapture.END_OF_SPEECH, MagicMock())  # an older recording
        controller.state = State.IDLE
        controller._auto_stopped(AudioCapture.END_OF_SPEECH, controller._capture)  # user already stopped
    stop.assert_not_called()


def test_start_wires_auto_stop_through_run_on_main():
    scheduled = []
    controller = FlowController(run_on_main=lambda fn, *args: scheduled.append((fn, args)))
    with patch("flow.controller.AudioCapture") as capture_class:
        assert controller.start()
    on_auto_stop = capture_class.call_args.kwargs["on_auto_stop"]
    on_auto_stop("end_of_speech")
    fn, args = scheduled[0]
    assert fn == controller._auto_stopped and args == ("end_of_speech", capture_class.return_value)


def test_pauses_shorter_than_ten_seconds_do_not_end_a_recording():
    from config import ENDPOINTING_SILENCE_AFTER_SPEECH

    assert ENDPOINTING_SILENCE_AFTER_SPEECH is None or ENDPOINTING_SILENCE_AFTER_SPEECH >= 10


def test_read_level_maps_dbfs_to_0_1_only_while_recording():
    controller = FlowController()
    assert controller.read_level() == 0.0  # idle: never asks the mic

    with patch("flow.controller.AudioCapture") as mock_capture_class:
        mock_capture = MagicMock()
        mock_capture_class.return_value = mock_capture
        controller.start()

        for rms, expected in ((10 ** (-50 / 20), 0.0), (10 ** (-30 / 20), 0.5), (10 ** (-10 / 20), 1.0),
                              (1.0, 1.0), (1e-6, 0.0), (0.0, 0.0)):
            mock_capture.read_level.return_value = rms
            assert controller.read_level() == pytest.approx(expected, abs=1e-9)


def _stopped_with_deferred_jobs(transcript="hello"):
    """A controller whose background jobs are queued, not run, so a test can
    act while a transcription is 'in flight'."""
    jobs, delivered = [], []
    controller = FlowController(
        on_transcript=delivered.append,
        run_in_background=lambda fn, *args: jobs.append((fn, args)),
    )
    audio = np.random.normal(0, 0.1, 16000).astype(np.float32)
    with patch("flow.controller.AudioCapture") as capture_class:
        capture_class.return_value.stop.return_value = audio
        controller.start()
        with patch("flow.controller.trim_silence", return_value=audio):
            assert controller.stop() is True
    assert controller.state == State.PROCESSING
    return controller, jobs, delivered


def _run(jobs, transcript="hello"):
    with patch("flow.controller.scan_hardware"), \
         patch("flow.controller.STTSelector") as selector_class:
        _mock_selector(selector_class, transcript=transcript)
        for fn, args in jobs:
            fn(*args)


def test_stop_returns_before_transcription_and_delivers_on_completion():
    controller, jobs, delivered = _stopped_with_deferred_jobs()
    assert [fn.__name__ for fn, _ in jobs] == ["_load_quietly", "_background_job"]
    assert delivered == []  # Stop() did not block on the model
    _run(jobs)
    assert len(delivered) == 1 and "hello" in delivered[0].lower()
    assert delivered == [controller.last_result.final]
    assert controller.state == State.INSERTING


def test_cancel_while_transcribing_drops_the_result():
    """Regression: Cancel used to be impossible while transcribing (the
    service was blocked in Stop()), so the text was typed anyway."""
    controller, jobs, delivered = _stopped_with_deferred_jobs()
    assert controller.cancel() is True
    assert controller.state == State.IDLE
    _run(jobs)  # the transcription finishes after the cancel
    assert delivered == []
    assert controller.state == State.IDLE
    assert controller.last_result is None


def test_a_cancelled_job_landing_late_cannot_hijack_a_newer_recording():
    controller, jobs, delivered = _stopped_with_deferred_jobs()
    controller.cancel()
    with patch("flow.controller.AudioCapture"):
        controller.start()  # user starts again before the old job lands
    _run(jobs)
    assert delivered == []
    assert controller.state == State.RECORDING


def test_service_runs_transcription_off_the_main_thread():
    import threading
    from flow.service import FlowService
    from unittest.mock import Mock
    service = FlowService.__new__(FlowService)
    seen = []
    with patch("flow.service.dbus.SessionBus"), patch("flow.service.dbus.service.BusName"), \
         patch("flow.service.Object.__init__"):
        service.__init__(bus=Mock())
    service._controller._run_in_background(lambda: seen.append(threading.current_thread().name))
    for thread in threading.enumerate():
        if thread.name == "flow-transcribe":
            thread.join(2)
    assert seen == ["flow-transcribe"]


def test_model_loads_while_the_user_speaks_when_running_in_background():
    jobs = []
    controller = FlowController(run_in_background=lambda fn, *args: jobs.append((fn, args)))
    with patch("flow.controller.AudioCapture"):
        controller.start()
    assert [fn.__name__ for fn, _ in jobs] == ["_load_quietly"]
    with patch("flow.controller.scan_hardware"), patch("flow.controller.STTSelector") as selector_class:
        selector, _ = _mock_selector(selector_class)
        jobs[0][0]()
        jobs[0][0]()  # a second preload is a no-op
        selector.select_and_load.assert_called_once()
    assert controller._selector is selector


def test_synchronous_controller_never_preloads():
    controller = FlowController()
    with patch("flow.controller.AudioCapture"), patch.object(controller, "_load_backend") as load:
        controller.start()
    load.assert_not_called()


def test_failed_preload_is_retried_and_reported_by_the_transcription():
    jobs, errors = [], []
    controller = FlowController(on_error=errors.append,
                                run_in_background=lambda fn, *args: jobs.append((fn, args)))
    with patch("flow.controller.AudioCapture"):
        controller.start()
    with patch.object(controller, "_load_backend", side_effect=RuntimeError("no speech model installed")):
        jobs[0][0]()
    assert controller._selector is None and errors == []


def test_dictation_uses_the_language_and_microphone_from_settings(tmp_path):
    import json
    from flow.settings import SettingsStore
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"version": 1, "language": "hi", "input_device": "USB Mic"}))
    controller = FlowController()
    controller.settings = SettingsStore(path)
    with patch("flow.controller.AudioCapture") as capture_class:
        controller.start()
    assert capture_class.call_args.kwargs["device"] == "USB Mic"
    with patch("flow.controller.scan_hardware"), patch("flow.controller.STTSelector") as selector_class:
        _, backend = _mock_selector(selector_class, transcript="नमस्ते")
        controller.state = State.PROCESSING
        controller._transcribe(np.zeros(16000, dtype=np.float32))
    assert backend.transcribe.call_args.kwargs["language"] == "hi"
    assert controller.engine().context is not None
    assert controller.last_result.final.startswith("नमस्ते")  # English rules never touch it


def _controller_with_mic(tmp_path, device):
    import json
    from flow.settings import SettingsStore
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"version": 1, "input_device": device}))
    errors = []
    controller = FlowController(on_error=errors.append)
    controller.settings = SettingsStore(path)
    return controller, errors


def _capture_class(openable):
    """AudioCapture stand-in whose start() works only for devices in `openable`."""
    opened = []

    def make(device=None, **_kwargs):
        capture = MagicMock()
        def start():
            if device not in openable:
                raise MicrophoneError(f"no device {device}")
            opened.append(device)
        capture.start.side_effect = start
        return capture
    return make, opened


def test_a_microphone_plugged_in_after_start_is_found_by_rescanning(tmp_path):
    controller, errors = _controller_with_mic(tmp_path, "USB Mic")
    openable = set()
    make, opened = _capture_class(openable)
    with patch("flow.controller.AudioCapture", side_effect=make), \
         patch("flow.controller.refresh_devices", side_effect=lambda: openable.add("USB Mic")) as rescan:
        assert controller.start() is True
    rescan.assert_called_once()
    assert opened == ["USB Mic"] and errors == []


def test_an_unplugged_microphone_falls_back_to_the_default_and_says_so(tmp_path):
    controller, errors = _controller_with_mic(tmp_path, "USB Mic")
    make, opened = _capture_class({None})
    with patch("flow.controller.AudioCapture", side_effect=make), patch("flow.controller.refresh_devices"):
        assert controller.start() is True
    assert opened == [None]
    assert controller.state == State.RECORDING
    assert errors == ["Microphone 'USB Mic' is not connected - using the system default"]


def test_no_microphone_at_all_returns_to_idle_with_both_errors(tmp_path):
    controller, errors = _controller_with_mic(tmp_path, "USB Mic")
    make, _ = _capture_class(set())
    with patch("flow.controller.AudioCapture", side_effect=make), patch("flow.controller.refresh_devices"):
        assert controller.start() is False
    assert controller.state == State.IDLE
    assert "USB Mic" in errors[0] and "system default failed too" in errors[0]
