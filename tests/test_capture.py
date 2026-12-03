import threading
import time

import numpy as np
import pytest
import sounddevice as sd

from flow.audio import capture as capture_module
from flow.audio.capture import AudioCapture, MicrophoneError, list_input_devices


class FakeStream:
    """Stands in for sd.InputStream: delivers blocks every 5 ms on a thread.

    Default: 16-sample blocks of counting values (1, 2, ...).
    source=array: plays that audio in 512-sample blocks (~6x real time), then silence.
    """

    instances = []

    def __init__(self, callback, channels, blocksize, fail_on_start=False, feed_blocks=None, source=None, **kwargs):
        self.callback = callback
        self.channels = channels
        self.source = source
        self.blocksize = 16 if source is None else 512
        self.fail_on_start = fail_on_start
        self.feed_blocks = feed_blocks  # None = forever; N = go silent after N blocks (unplugged)
        self.active = False
        self.closed = False
        self.kwargs = kwargs
        FakeStream.instances.append(self)

    def start(self):
        if self.fail_on_start:
            raise sd.PortAudioError("Error opening InputStream: Invalid device")
        self.active = True
        threading.Thread(target=self._feed, daemon=True).start()

    def _feed(self):
        sent = 0
        while self.active and not self.closed:
            if self.feed_blocks is not None and sent >= self.feed_blocks:
                return
            if self.source is None:
                block = np.full((self.blocksize, self.channels), sent + 1, dtype=np.float32)
            else:
                piece = self.source[sent * self.blocksize:(sent + 1) * self.blocksize]
                piece = np.pad(piece, (0, self.blocksize - len(piece)))
                block = np.repeat(piece[:, None], self.channels, axis=1).astype(np.float32)
            self.callback(block, self.blocksize, None, sd.CallbackFlags())
            sent += 1
            time.sleep(0.005)

    def close(self):
        self.closed = True
        self.active = False


@pytest.fixture
def fake_stream(monkeypatch):
    FakeStream.instances = []
    options = {}

    def factory(**kwargs):
        return FakeStream(**{**kwargs, **options})

    monkeypatch.setattr(capture_module.sd, "InputStream", factory)
    return options


def make_capture(**kwargs):
    defaults = dict(max_seconds=5, stall_seconds=0.3, poll_seconds=0.02)
    return AudioCapture(**{**defaults, **kwargs})


def test_start_stop_returns_mono_audio_and_closes_mic(fake_stream):
    capture = make_capture()

    capture.start()
    assert capture.recording
    time.sleep(0.1)
    audio = capture.stop()

    assert not capture.recording
    assert FakeStream.instances[0].closed
    assert capture.stop_reason == AudioCapture.USER
    assert audio.ndim == 1 and audio.dtype == np.float32
    assert len(audio) % 16 == 0 and len(audio) >= 32
    assert capture.duration(audio) == len(audio) / 16000
    # Blocks arrive in order: 1,1,...,2,2,...
    assert audio[0] == 1 and audio[-1] == len(audio) // 16


def test_cancel_discards_audio_and_closes_mic(fake_stream):
    capture = make_capture()

    capture.start()
    time.sleep(0.05)
    capture.cancel()

    assert FakeStream.instances[0].closed
    assert capture.stop_reason == AudioCapture.CANCELLED
    assert capture.stop() is None


def test_watchdog_closes_mic_at_max_duration_and_keeps_audio(fake_stream):
    capture = make_capture(max_seconds=0.15)

    capture.start()
    time.sleep(0.4)

    assert not capture.recording
    assert FakeStream.instances[0].closed
    assert capture.stop_reason == AudioCapture.MAX_DURATION
    assert capture.stop() is not None
    assert capture.stop_reason == AudioCapture.MAX_DURATION


def test_device_that_goes_silent_is_treated_as_disconnected(fake_stream):
    fake_stream["feed_blocks"] = 3
    capture = make_capture(stall_seconds=0.1)

    capture.start()
    time.sleep(0.4)

    assert not capture.recording
    assert capture.stop_reason == AudioCapture.DISCONNECTED
    assert len(capture.stop()) == 3 * 16


def test_stream_that_dies_is_treated_as_disconnected(fake_stream):
    capture = make_capture()

    capture.start()
    time.sleep(0.05)
    FakeStream.instances[0].active = False  # PortAudio stopped the stream (device lost)
    time.sleep(0.1)

    assert not capture.recording
    assert capture.stop_reason == AudioCapture.DISCONNECTED


def test_unavailable_microphone_raises_and_retry_works(fake_stream):
    fake_stream["fail_on_start"] = True
    capture = make_capture(device="USB Mic")

    with pytest.raises(MicrophoneError, match="USB Mic"):
        capture.start()

    assert not capture.recording
    assert FakeStream.instances[0].closed

    fake_stream["fail_on_start"] = False
    capture.start()
    assert capture.recording
    capture.cancel()


def test_double_start_is_rejected(fake_stream):
    capture = make_capture()
    capture.start()

    with pytest.raises(MicrophoneError, match="Already recording"):
        capture.start()

    capture.cancel()
    assert len(FakeStream.instances) == 1


def test_stereo_capture_keeps_channels(fake_stream):
    capture = make_capture(channels=2)
    capture.start()
    time.sleep(0.05)
    audio = capture.stop()

    assert audio.shape[1] == 2


def test_stream_receives_requested_format(fake_stream):
    capture = make_capture(device=3, sample_rate=16000)
    capture.start()
    capture.cancel()

    kwargs = FakeStream.instances[0].kwargs
    assert kwargs["device"] == 3
    assert kwargs["samplerate"] == 16000
    assert kwargs["dtype"] == "float32"


def test_list_input_devices_hides_outputs_and_monitors(monkeypatch):
    devices = [
        {"name": "Speaker", "hostapi": 0, "max_input_channels": 0, "default_samplerate": 48000.0},
        {"name": "Built-in Mic", "hostapi": 0, "max_input_channels": 2, "default_samplerate": 48000.0},
        {"name": "alsa_output.speaker.monitor", "hostapi": 1, "max_input_channels": 2, "default_samplerate": 48000.0},
        {"name": "USB Mic", "hostapi": 1, "max_input_channels": 1, "default_samplerate": 44100.0},
    ]
    monkeypatch.setattr(capture_module.sd, "query_devices", lambda: devices)
    monkeypatch.setattr(capture_module.sd, "query_hostapis", lambda: [{"name": "ALSA"}, {"name": "PulseAudio"}])
    monkeypatch.setattr(capture_module.sd.default, "device", [3, 0])

    result = list_input_devices()

    assert [d["name"] for d in result] == ["Built-in Mic", "USB Mic"]
    assert [d["is_default"] for d in result] == [False, True]
    assert result[1]["host_api"] == "PulseAudio"


def test_list_input_devices_reports_broken_audio_system(monkeypatch):
    def broken():
        raise sd.PortAudioError("no audio")

    monkeypatch.setattr(capture_module.sd, "query_devices", broken)

    with pytest.raises(MicrophoneError, match="Audio system unavailable"):
        list_input_devices()


def test_voice_listener_returns_none_when_mic_missing(monkeypatch, capsys):
    from voice import listener as listener_module

    def failing_start(self):
        raise MicrophoneError("Could not open default microphone: gone")

    monkeypatch.setattr(listener_module.AudioCapture, "start", failing_start)

    assert listener_module.VoiceListener().record() is None
    assert "Could not open default microphone" in capsys.readouterr().out


def wait_until_stopped(capture, timeout=5.0):
    deadline = time.monotonic() + timeout
    while capture.recording and time.monotonic() < deadline:
        time.sleep(0.02)


def test_endpointer_stops_capture_after_speech_ends(fake_stream, speech_en):
    from flow.audio.vad import Endpointer

    fake_stream["source"] = speech_en
    capture = make_capture(endpointer=Endpointer(silence_seconds=0.5))

    capture.start()
    wait_until_stopped(capture)

    assert not capture.recording
    assert FakeStream.instances[0].closed
    assert capture.stop_reason == AudioCapture.END_OF_SPEECH
    audio = capture.stop()
    # Whole utterance kept, plus at least the 0.5 s of trailing silence.
    assert len(audio) >= len(speech_en)
    assert contains_samples(audio, speech_en[-8000:])


def test_endpointer_stops_capture_when_nobody_speaks(fake_stream):
    from flow.audio.vad import Endpointer

    fake_stream["source"] = np.zeros(1, dtype=np.float32)
    capture = make_capture(endpointer=Endpointer(no_speech_seconds=1.0))

    capture.start()
    wait_until_stopped(capture)

    assert capture.stop_reason == AudioCapture.NO_SPEECH


def test_endpointer_is_reset_between_recordings(fake_stream, speech_en):
    from flow.audio.vad import Endpointer

    fake_stream["source"] = speech_en
    endpointer = Endpointer(silence_seconds=0.5)
    capture = make_capture(endpointer=endpointer)

    for _ in range(2):
        capture.start()
        wait_until_stopped(capture)
        assert capture.stop_reason == AudioCapture.END_OF_SPEECH
        capture.stop()


def contains_samples(haystack, needle):
    return haystack.tobytes().find(needle.astype(np.float32).tobytes()) != -1


def test_voice_listener_returns_trimmed_speech(fake_stream, monkeypatch, speech_en):
    from voice.listener import VoiceListener

    fake_stream["source"] = np.concatenate([np.zeros(16000, dtype=np.float32), speech_en])
    # Press ENTER once the fake mic has played the clip and ~1 s of silence after it.
    monkeypatch.setattr("builtins.input", lambda *args: time.sleep(1.5))

    listener = VoiceListener()
    audio = listener.record()

    assert audio is not None and not listener.recording
    # Leading 1 s and trailing silence trimmed; speech kept.
    assert len(audio) < len(speech_en) + 16000
    assert listener.duration(audio) > 3.5


def test_voice_listener_returns_none_for_silence(fake_stream, monkeypatch):
    from voice.listener import VoiceListener

    fake_stream["source"] = np.zeros(1, dtype=np.float32)
    monkeypatch.setattr("builtins.input", lambda *args: time.sleep(0.3))

    assert VoiceListener().record() is None


def test_auto_stop_is_reported_once_with_its_reason(fake_stream):
    fake_stream["feed_blocks"] = 3
    reasons = []
    capture = make_capture(stall_seconds=0.1, on_auto_stop=reasons.append)
    capture.start()
    time.sleep(0.4)
    assert reasons == [AudioCapture.DISCONNECTED]


def test_user_stop_and_cancel_are_not_reported_as_auto_stops(fake_stream):
    reasons = []
    capture = make_capture(on_auto_stop=reasons.append)
    capture.start()
    time.sleep(0.05)
    capture.stop()
    capture.start()
    time.sleep(0.05)
    capture.cancel()
    time.sleep(0.1)
    assert reasons == []


def test_read_level_reports_loudest_block_then_resets():
    capture = make_capture()
    capture._callback(np.full((16, 1), 0.1, np.float32), 16, None, sd.CallbackFlags())
    capture._callback(np.full((16, 1), 0.5, np.float32), 16, None, sd.CallbackFlags())
    capture._callback(np.full((16, 1), 0.2, np.float32), 16, None, sd.CallbackFlags())

    assert capture.read_level() == pytest.approx(0.5)
    assert capture.read_level() == 0.0  # reset: a silent gap reads as silence
