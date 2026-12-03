"""Paste original instead: in memory only, never into a different field."""

from unittest.mock import MagicMock, Mock, patch

import numpy as np
import pytest

from flow.insert import focus
from flow.text.model import Result

try:
    import dbus
    from dbus.mainloop.glib import DBusGMainLoop
    from flow.controller import FlowController, State
    from flow.service import FlowService
    HAS_DBUS = True
except ImportError:
    HAS_DBUS = False

needs_dbus = pytest.mark.skipif(not HAS_DBUS, reason="dbus-python not installed")


# ---- focus.replace_before_caret ------------------------------------------------

class FakeField:
    """An AT-SPI text field: text, caret at the end."""

    def __init__(self, text, editable=True):
        self.text = text
        self.editable = editable

    def get_text_iface(self):
        return self

    def get_editable_text_iface(self):
        return self if self.editable else None

    def get_caret_offset(self):
        return len(self.text)

    def get_text(self, start, end):
        return self.text[start:end]

    def insert_text(self, position, text, length):
        self.text = self.text[:position] + text + self.text[position:]
        return True

    def delete_text(self, start, end):
        self.text = self.text[:start] + self.text[end:]
        return True


@pytest.fixture
def focused(monkeypatch):
    def set_focus(field, password=False):
        monkeypatch.setitem(focus._state, "focused", field)
        monkeypatch.setitem(focus._state, "password", password)
    return set_focus


def test_replaces_only_the_verified_text_before_the_caret(focused):
    field = FakeField("Dear team, Meet at 3.")
    focused(field)
    assert focus.replace_before_caret(field, "Meet at 3.", "meet at 2 actually 3")
    assert field.text == "Dear team, meet at 2 actually 3"


@pytest.mark.parametrize("setup", ["other_field", "edited", "password", "not_editable", "no_target"])
def test_refuses_and_touches_nothing_when_anything_differs(focused, setup):
    field = FakeField("Dear team, Meet at 3.", editable=setup != "not_editable")
    if setup == "other_field":
        focused(FakeField("Meet at 3."))
    elif setup == "edited":
        field.text += " Thanks"
        focused(field)
    else:
        focused(field, password=setup == "password")
    before = field.text
    target = None if setup == "no_target" else field
    assert not focus.replace_before_caret(target, "Meet at 3.", "meet at 2 actually 3")
    assert field.text == before


def test_a_failed_delete_keeps_both_texts_rather_than_losing_one(focused):
    field = FakeField("Meet at 3.")
    field.delete_text = Mock(return_value=False)
    focused(field)
    assert not focus.replace_before_caret(field, "Meet at 3.", "meet at 2 actually 3")
    assert field.text == "Meet at 3.meet at 2 actually 3"


# ---- service -----------------------------------------------------------------

def _service(mode, inserter):
    with patch("flow.service.load_mode", return_value=mode):
        service = FlowService(bus=dbus.SessionBus(private=True, mainloop=DBusGMainLoop()))
    service._inserter = inserter
    service.TranscriptReady = Mock()
    service.Delivered = Mock()
    return service


def _dictate(service, raw, final):
    service._controller.last_result = Result(raw, final, "smart")
    service._on_transcript(final)


def _inserter(method="PortalInserter"):
    return MagicMock(insert=Mock(return_value=True), copy_to_clipboard=Mock(return_value=True), last_method=method)


@needs_dbus
def test_clipboard_delivery_copies_the_original():
    inserter = _inserter()
    service = _service("clipboard", inserter)
    _dictate(service, "meet at 2 actually 3", "Meet at 3.")
    assert service.PasteOriginal() == "clipboard"
    assert inserter.copy_to_clipboard.call_args_list[-1].args == ("meet at 2 actually 3",)


@needs_dbus
def test_typed_text_is_replaced_in_the_same_field(focused):
    field = FakeField("")
    focused(field)
    inserter = _inserter()
    inserter.insert.side_effect = lambda text: field.insert_text(0, text, len(text))
    service = _service("insert", inserter)
    _dictate(service, "meet at 2 actually 3", "Meet at 3.")
    assert service.PasteOriginal() == "replaced"
    assert field.text == "meet at 2 actually 3"
    assert service.PasteOriginal() == "unchanged"


@needs_dbus
def test_after_focus_moves_it_only_copies_and_never_types(focused):
    field = FakeField("Meet at 3.")
    focused(field)
    inserter = _inserter()
    service = _service("insert", inserter)
    _dictate(service, "meet at 2 actually 3", "Meet at 3.")
    other = FakeField("unrelated text")
    focused(other)
    assert service.PasteOriginal() == "clipboard"
    assert other.text == "unrelated text" and field.text == "Meet at 3."
    inserter.insert.assert_called_once_with("Meet at 3.")  # only the original delivery


@needs_dbus
def test_unchanged_and_unavailable():
    service = _service("clipboard", _inserter())
    assert service.PasteOriginal() == "unavailable"
    _dictate(service, "Hello world.", "Hello world.")
    assert service.PasteOriginal() == "unchanged"


@needs_dbus
def test_original_is_dropped_when_a_new_dictation_starts():
    service = _service("clipboard", _inserter())
    _dictate(service, "um hi", "Hi.")
    service._on_state_changed(State.IDLE, State.RECORDING)
    service._on_state_changed(State.RECORDING, State.IDLE)
    assert service.PasteOriginal() == "unavailable"


@needs_dbus
def test_original_expires():
    service = _service("clipboard", _inserter())
    _dictate(service, "um hi", "Hi.")
    assert service._original_timer is not None
    service._original_expired()
    assert service.PasteOriginal() == "unavailable"


@needs_dbus
def test_not_available_while_busy():
    service = _service("clipboard", _inserter())
    _dictate(service, "um hi", "Hi.")
    service._state = State.PROCESSING
    assert service.PasteOriginal() == "unavailable"


@needs_dbus
def test_failed_delivery_keeps_nothing():
    inserter = _inserter()
    inserter.copy_to_clipboard.return_value = False
    service = _service("clipboard", inserter)
    _dictate(service, "um hi", "Hi.")
    assert service._original is None


@needs_dbus
def test_delivery_writes_nothing_to_disk(capsys):
    service = _service("clipboard", _inserter())
    with patch("builtins.open", side_effect=AssertionError("file I/O")), \
         patch("pathlib.Path.write_text", side_effect=AssertionError("file I/O")):
        _dictate(service, "my secret is 2 actually 3", "My secret is 3.")
        assert service.PasteOriginal() == "clipboard"
    captured = capsys.readouterr()
    assert "secret" not in captured.out + captured.err


# ---- controller ----------------------------------------------------------------

def _run_controller(controller, transcript):
    with patch("flow.controller.AudioCapture") as capture_class, \
         patch("flow.controller.scan_hardware"), \
         patch("flow.controller.STTSelector") as selector_class:
        selector_class.return_value.backend.transcribe.return_value = transcript
        audio = np.zeros(16000, dtype=np.float32)
        capture_class.return_value.stop.return_value = audio
        controller.start()
        with patch("flow.controller.trim_silence", return_value=audio):
            controller.stop()


@needs_dbus
def test_controller_keeps_raw_and_final():
    delivered = []
    controller = FlowController(on_transcript=delivered.append)
    _run_controller(controller, "the the cat")
    assert delivered == ["The cat."]
    assert controller.last_result.raw == "the the cat"


@needs_dbus
def test_engine_crash_still_delivers_the_raw_transcript():
    delivered = []
    controller = FlowController(on_transcript=delivered.append)
    controller._engine = Mock(process=Mock(side_effect=RuntimeError("bug")))
    _run_controller(controller, " the the cat ")
    assert delivered == ["the the cat"]
    assert controller.state == State.INSERTING  # waiting for delivery, not stuck in PROCESSING


@needs_dbus
def test_a_second_dictation_cannot_start_while_one_is_in_flight():
    controller = FlowController()
    controller.state = State.PROCESSING
    assert controller.start() is False
    controller.state = State.INSERTING
    assert controller.start() is False
