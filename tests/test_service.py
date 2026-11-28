"""Tests for FlowService D-Bus interface.

Skip if dbus-python not installed (optional for desktop use).

Uses a REAL dbus connection (private=True, so each test gets its own
connection and can independently claim the well-known name without
"already registered" conflicts) rather than mocking dbus.SessionBus/
dbus.service.BusName. An earlier version of this file mocked those and
every test passed - but they were never actually exercised until
dbus-python was installed for real (Step 3), at which point all 12
failed with "isinstance() arg 2 must be a type": patching
dbus.service.BusName replaces that name globally on the real dbus.service
module, which is also what dbus-python's OWN Object.__init__() uses for
its internal isinstance(conn, BusName) check - so the mock broke the
library's own internals, not just this code's usage of them. Real
connections avoid that whole class of problem and actually prove the
service registers and runs.
"""

from unittest.mock import Mock, MagicMock, patch

import pytest

try:
    import dbus
    from dbus.mainloop.glib import DBusGMainLoop
    from flow.service import FlowService
    from flow.controller import State
    HAS_DBUS = True
except ImportError:
    HAS_DBUS = False

pytestmark = pytest.mark.skipif(
    not HAS_DBUS,
    reason="dbus-python not installed (optional for desktop)",
)


def _private_bus():
    return dbus.SessionBus(private=True, mainloop=DBusGMainLoop())


def _service(**kwargs):
    with patch("flow.service.ClipboardInserter") as mock_clipboard_class:
        mock_clipboard_class.return_value = MagicMock(copy_to_clipboard=Mock(return_value=True))
        return FlowService(bus=_private_bus(), **kwargs)


def test_service_registers_real_bus_name():
    """Proves the actual registration bug (fixed: mainloop must be
    attached before the connection, not after in run()) stays fixed."""
    service = _service()
    assert service.bus.get_unique_name()


def test_service_initializes_in_idle():
    service = _service()
    assert service._state == State.IDLE


def test_service_start_method():
    service = _service()
    service._controller.start = Mock(return_value=True)

    result = service.Start()

    assert result is True
    service._controller.start.assert_called_once()


def test_service_stop_method():
    service = _service()
    service._controller.stop = Mock(return_value=True)

    result = service.Stop()

    assert result is True
    service._controller.stop.assert_called_once()


def test_service_cancel_method():
    service = _service()
    service._controller.cancel = Mock(return_value=True)

    result = service.Cancel()

    assert result is True
    service._controller.cancel.assert_called_once()


def test_service_toggle_method():
    service = _service()
    service._controller.toggle = Mock(return_value=True)

    result = service.Toggle()

    assert result is True
    service._controller.toggle.assert_called_once()


def test_service_get_state_property():
    service = _service()
    service._state = State.RECORDING

    assert service.Get(service.INTERFACE, "State") == "recording"


def test_service_get_all_properties():
    service = _service()
    service._state = State.PROCESSING

    assert service.GetAll(service.INTERFACE)["State"] == "processing"


def test_service_get_unknown_property_raises():
    service = _service()

    with pytest.raises(dbus.exceptions.DBusException, match="Unknown property"):
        service.Get(service.INTERFACE, "UnknownProperty")


def test_service_set_property_raises():
    service = _service()

    with pytest.raises(dbus.exceptions.DBusException, match="read-only"):
        service.Set(service.INTERFACE, "State", "idle")


def test_service_state_changed_callback():
    service = _service()
    service.StateChanged = Mock()

    service._on_state_changed(State.IDLE, State.RECORDING)

    assert service._state == State.RECORDING
    service.StateChanged.assert_called_once_with("idle", "recording")


def test_service_error_callback():
    service = _service()
    service.Error = Mock()

    service._on_error("Test error")

    service.Error.assert_called_once_with("Test error")


def test_service_transcript_callback():
    """TranscriptReady signal emitted when transcription ready."""
    service = _service()
    service.TranscriptReady = Mock()

    service._on_transcript("hello world")

    service.TranscriptReady.assert_called_once_with("hello world")


def test_service_transcript_callback_copies_to_clipboard_in_clipboard_mode():
    """Default mode is clipboard: _on_transcript must actually copy, not
    just signal - this is the real pipeline wiring, not the manual demo
    in flow/__main__.py."""
    with patch("flow.service.ClipboardInserter") as mock_clipboard_class:
        mock_clipboard = MagicMock(copy_to_clipboard=Mock(return_value=True))
        mock_clipboard_class.return_value = mock_clipboard

        service = FlowService(bus=_private_bus())
        service.TranscriptReady = Mock()
        assert service._mode == "clipboard"

        service._on_transcript("hello world")

        mock_clipboard.copy_to_clipboard.assert_called_once_with("hello world")


def test_service_transcript_callback_constructs_clipboard_lazily_once():
    """ClipboardInserter() should be constructed at most once, not per transcript."""
    with patch("flow.service.ClipboardInserter") as mock_clipboard_class:
        mock_clipboard_class.return_value = MagicMock(copy_to_clipboard=Mock(return_value=True))

        service = FlowService(bus=_private_bus())
        service.TranscriptReady = Mock()

        service._on_transcript("first")
        service._on_transcript("second")

        mock_clipboard_class.assert_called_once()


def test_service_transcript_callback_review_mode_never_touches_clipboard():
    """review mode must not copy or type - the indicator's review bubble
    reads the text straight off the TranscriptReady signal instead."""
    with patch("flow.service.ClipboardInserter") as mock_clipboard_class:
        with patch("flow.service.save_mode"):
            service = FlowService(bus=_private_bus())
            service.SetMode("review")
            service.TranscriptReady = Mock()

            service._on_transcript("hello world")

            mock_clipboard_class.assert_not_called()
            service.TranscriptReady.assert_called_once_with("hello world")


def test_service_transcript_callback_never_raises_when_no_clipboard_tool_available():
    """If no clipboard tool exists at all (ClipboardInserter() raises),
    _on_transcript must not raise - the signal still fired with the real
    text, which is what matters if delivery genuinely can't happen."""
    with patch("flow.service.ClipboardInserter", side_effect=ImportError("no tool")):
        service = FlowService(bus=_private_bus())
        service.TranscriptReady = Mock()

        service._on_transcript("hello world")  # must not raise

        service.TranscriptReady.assert_called_once_with("hello world")


def test_service_transcript_callback_survives_copy_failure():
    """copy_to_clipboard() returning False (not raising) must not crash the callback."""
    with patch("flow.service.ClipboardInserter") as mock_clipboard_class:
        mock_clipboard_class.return_value = MagicMock(copy_to_clipboard=Mock(return_value=False))

        service = FlowService(bus=_private_bus())
        service.TranscriptReady = Mock()

        service._on_transcript("hello world")  # must not raise

        service.TranscriptReady.assert_called_once_with("hello world")


def test_service_transcript_callback_returns_controller_to_idle():
    """finish() must run after delivery so the next toggle can start a
    new recording - without it the controller stays stuck at INSERTING
    forever after the first dictation."""
    from flow.controller import State

    service = _service()
    service.TranscriptReady = Mock()
    service._controller.state = State.INSERTING

    service._on_transcript("hello world")

    assert service._controller.state == State.IDLE


def test_service_transcript_callback_returns_to_idle_even_if_delivery_raises():
    with patch("flow.service.ClipboardInserter", side_effect=RuntimeError("boom")):
        from flow.controller import State

        service = FlowService(bus=_private_bus())
        service.TranscriptReady = Mock()
        service._controller.state = State.INSERTING

        service._on_transcript("hello world")

        assert service._controller.state == State.IDLE


def test_service_set_mode_rejects_unknown_mode():
    service = _service()
    assert service._mode == "clipboard"

    result = service.SetMode("insert")

    assert result is False
    assert service._mode == "clipboard"


def test_service_set_mode_switches_and_persists():
    with patch("flow.service.save_mode") as mock_save:
        service = _service()
        service.ModeChanged = Mock()

        result = service.SetMode("review")

        assert result is True
        assert service._mode == "review"
        assert service.Get(service.INTERFACE, "Mode") == "review"
        mock_save.assert_called_once_with("review")
        service.ModeChanged.assert_called_once_with("review")


def test_service_registers_hotkey_when_enabled():
    mock_manager = MagicMock()
    mock_manager.register.return_value = True
    mock_manager.trigger_name = "portal"
    mock_manager.describe.return_value = "<Super><Alt>d"

    service = _service(enable_hotkey=True, hotkey_manager=mock_manager)

    mock_manager.register.assert_called_once()
    action, callback = mock_manager.register.call_args[0]
    assert action == "toggle"
    assert callback == service._on_hotkey_toggle


def test_service_hotkey_registration_failure_does_not_raise():
    """If the portal is unavailable, the service must keep constructing
    and running - `pinky-flow toggle` is still a working fallback."""
    mock_manager = MagicMock()
    mock_manager.register.side_effect = RuntimeError("portal unavailable")

    service = _service(enable_hotkey=True, hotkey_manager=mock_manager)

    assert service._hotkey_manager is None


def test_service_hotkey_not_registered_when_disabled():
    """Default (enable_hotkey=False) must never touch a hotkey backend -
    this is what keeps every other test in this file from hitting the
    real xdg-desktop-portal on whatever session bus they run against."""
    service = _service()
    assert service._hotkey_manager is None


def test_service_hotkey_toggle_calls_toggle():
    mock_manager = MagicMock(register=Mock(return_value=True), trigger_name="portal")
    service = _service(enable_hotkey=True, hotkey_manager=mock_manager)
    service.Toggle = Mock(return_value=True)

    service._on_hotkey_toggle()

    service.Toggle.assert_called_once()


def test_service_hotkey_toggle_debounces_rapid_repeats():
    """A second Activated firing within HOTKEY_DEBOUNCE_SECONDS of the
    last must be ignored - guards against key-repeat or a duplicate
    portal delivery starting a second recording before the first
    transcript has been delivered."""
    mock_manager = MagicMock(register=Mock(return_value=True), trigger_name="portal")
    service = _service(enable_hotkey=True, hotkey_manager=mock_manager)
    service.Toggle = Mock(return_value=True)

    service._on_hotkey_toggle()
    service._on_hotkey_toggle()
    service._on_hotkey_toggle()

    service.Toggle.assert_called_once()


def test_service_hotkey_toggle_fires_again_after_debounce_window():
    mock_manager = MagicMock(register=Mock(return_value=True), trigger_name="portal")
    service = _service(enable_hotkey=True, hotkey_manager=mock_manager)
    service.Toggle = Mock(return_value=True)

    service._on_hotkey_toggle()
    service._last_hotkey_toggle_at -= 1.0  # pretend the debounce window has passed
    service._on_hotkey_toggle()

    assert service.Toggle.call_count == 2
