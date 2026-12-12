"""Snippets: whole-dictation triggers expand to stored text (TXT-9)."""

import os

import numpy as np
from unittest.mock import MagicMock, patch

from flow.snippets import load_snippets, parse
from flow.text.engine import TextEngine

FILE = """# comment
my address => 12 Lake Road\\nHyderabad 500001
Sign off => Thanks,\\nSantosh
broken line without arrow
 => no trigger
empty =>
"""


def test_parse_reads_triggers_and_line_breaks():
    snippets = parse(FILE)
    assert snippets == {"my address": "12 Lake Road\nHyderabad 500001", "sign off": "Thanks,\nSantosh"}


def test_a_whole_dictation_trigger_expands_verbatim_ignoring_case_and_punctuation():
    engine = TextEngine(mode="light", snippets=parse(FILE))
    result = engine.process("  My address. ")
    assert result.final == "12 Lake Road\nHyderabad 500001"
    assert result.raw == "  My address. "
    assert [e.rule for e in result.edits] == ["snippet"]
    assert TextEngine(mode="smart", snippets=parse(FILE)).process("sign-off!").final == "Thanks,\nSantosh"


def test_a_trigger_inside_ordinary_speech_never_fires():
    engine = TextEngine(mode="smart", snippets=parse(FILE))
    assert "Lake Road" not in engine.process("send it to my address please").final


def test_raw_mode_never_expands():
    assert TextEngine(mode="raw", snippets=parse(FILE)).process("my address").final == "my address"


def test_missing_or_unreadable_file_means_no_snippets(tmp_path):
    assert load_snippets(tmp_path / "nope.txt") == {}
    bad = tmp_path / "bad.txt"
    bad.write_bytes(b"\xff\xfe\x00bad")
    assert load_snippets(bad) == {}


def test_word_files_edited_while_running_apply_on_the_next_dictation(tmp_path):
    """Regression: vocabulary/replacements were read once at start-up,
    although Preferences said edits apply on the next recording."""
    from flow.controller import FlowController, State
    vocab, repl, snip = tmp_path / "v.txt", tmp_path / "r.txt", tmp_path / "s.txt"
    vocab.write_text("Pinky\n")
    repl.write_text("")
    snip.write_text("")
    with patch("flow.controller.VOCABULARY_PATH", vocab), patch("flow.controller.REPLACEMENTS_PATH", repl), \
         patch("flow.controller.SNIPPETS_PATH", snip):
        controller = FlowController()
        backend = MagicMock()
        backend.transcribe.return_value = "my address"
        controller._selector = MagicMock(backend=backend)
        controller.state = State.PROCESSING
        assert controller._transcribe(np.zeros(160, dtype=np.float32)) == "My address."
        snip.write_text("my address => 12 Lake Road\n")
        vocab.write_text("Pinky\nKubernetes\n")
        os.utime(snip, ns=(1, 10**18)); os.utime(vocab, ns=(1, 10**18))
        controller.state = State.PROCESSING
        assert controller._transcribe(np.zeros(160, dtype=np.float32)) == "12 Lake Road"
        assert "Kubernetes" in backend.transcribe.call_args.kwargs["hotwords"]


def test_a_broken_engine_still_delivers_the_raw_transcript():
    from flow.controller import FlowController, State
    controller = FlowController()
    backend = MagicMock()
    backend.transcribe.return_value = "hello there"
    controller._selector = MagicMock(backend=backend)
    controller.state = State.PROCESSING
    with patch.object(controller, "engine", side_effect=RuntimeError("bad settings")):
        assert controller._transcribe(np.zeros(160, dtype=np.float32)) == "hello there"
