import numpy as np
from faster_whisper.vad import get_vad_model

from flow.audio.vad import Endpointer, trim_silence

SR = 16000


def silence(seconds):
    return np.zeros(int(seconds * SR), dtype=np.float32)


def voiced_bounds(audio, level=0.02):
    voiced = np.flatnonzero(np.abs(audio) > level)
    return voiced[0], voiced[-1]


def contains(haystack, needle):
    return haystack.tobytes().find(needle.tobytes()) != -1


def feed_in_chunks(endpointer, audio, chunk=1600):
    """Feed like a live mic (100 ms chunks). Returns (verdict, samples fed when it fired)."""
    for start in range(0, len(audio), chunk):
        verdict = endpointer.feed(audio[start:start + chunk])
        if verdict:
            return verdict, start + chunk
    return None, len(audio)


# ------------------------------------------------------------
# trim_silence
# ------------------------------------------------------------

def test_trim_returns_none_without_speech():
    assert trim_silence(None) is None
    assert trim_silence(np.zeros(0, dtype=np.float32)) is None
    assert trim_silence(silence(3)) is None

    noise = np.random.default_rng(0).normal(0, 0.01, 3 * SR).astype(np.float32)
    assert trim_silence(noise) is None


def test_trim_removes_leading_and_trailing_silence_but_keeps_every_word(speech_en):
    padded = np.concatenate([silence(1.5), speech_en, silence(2.5)])
    first, last = voiced_bounds(speech_en)

    trimmed = trim_silence(padded, pad_ms=300)

    assert trimmed is not None
    assert len(trimmed) < len(padded) - 3 * SR
    # The first and last 200 ms of actual speech survive untouched.
    assert contains(trimmed, speech_en[first:first + 3200])
    assert contains(trimmed, speech_en[last - 3200:last + 1])


def test_trim_shrinks_long_pauses_between_sentences(speech_en):
    two_utterances = np.concatenate([speech_en, silence(4), speech_en])

    trimmed = trim_silence(two_utterances, pad_ms=300)

    assert len(trimmed) < len(two_utterances) - 3 * SR
    assert len(trimmed) > 2 * (len(speech_en) - SR)


def test_trim_accepts_2d_input(speech_en):
    assert trim_silence(speech_en.reshape(-1, 1)) is not None


# ------------------------------------------------------------
# Endpointer
# ------------------------------------------------------------

def test_streaming_probabilities_match_faster_whisper_batch(speech_en):
    audio = speech_en[: len(speech_en) // 512 * 512]
    expected = get_vad_model()(audio).reshape(-1)

    endpointer = Endpointer()
    streamed = np.concatenate(
        [endpointer.probabilities(audio[i:i + 1000]) for i in range(0, len(audio), 1000)]
    )

    np.testing.assert_allclose(streamed, expected[: len(streamed)], atol=1e-6)
    assert len(streamed) == len(expected)


def test_end_of_speech_fires_after_silence_not_during_the_sentence(speech_en):
    lead = 1.0
    audio = np.concatenate([silence(lead), speech_en, silence(3)])
    _, last = voiced_bounds(speech_en)
    speech_end = int(lead * SR) + last

    endpointer = Endpointer(silence_seconds=1.0)
    verdict, fired_at = feed_in_chunks(endpointer, audio)

    assert verdict == Endpointer.END_OF_SPEECH
    # Not before the last word plus the full timeout (the comma pause mustn't trigger it)...
    assert fired_at >= speech_end + 1.0 * SR
    # ...and not much later either (latency budget: timeout + 0.5 s).
    assert fired_at <= speech_end + 1.5 * SR


def test_silence_timeout_is_configurable(speech_en):
    audio = np.concatenate([speech_en, silence(3)])

    fired = {}
    for timeout in (0.5, 2.0):
        _, fired[timeout] = feed_in_chunks(Endpointer(silence_seconds=timeout), audio)

    assert fired[2.0] - fired[0.5] >= 1.3 * SR


def test_no_speech_timeout():
    endpointer = Endpointer(no_speech_seconds=1.5)

    verdict, fired_at = feed_in_chunks(endpointer, silence(5))

    assert verdict == Endpointer.NO_SPEECH
    assert 1.5 * SR <= fired_at <= 1.7 * SR


def test_silence_alone_never_ends_without_no_speech_timeout():
    assert feed_in_chunks(Endpointer(), silence(5)) == (None, 5 * SR)


def test_reset_starts_fresh(speech_en):
    endpointer = Endpointer(silence_seconds=0.5)
    feed_in_chunks(endpointer, np.concatenate([speech_en, silence(1)]))
    assert endpointer.speech_started

    endpointer.reset()

    assert not endpointer.speech_started
    assert endpointer.samples_seen == 0
    assert feed_in_chunks(endpointer, silence(2))[0] is None
