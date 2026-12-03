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
    with patch("flow.service.get_inserter") as mock_get, patch("flow.service.load_mode", return_value="clipboard"):
        mock_get.return_value = MagicMock(copy_to_clipboard=Mock(return_value=True), insert=Mock(return_value=True), last_method="ClipboardInserter")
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
    with patch("flow.service.get_inserter") as mock_get, patch("flow.service.load_mode", return_value="clipboard"):
        mock_clipboard = MagicMock(copy_to_clipboard=Mock(return_value=True), insert=Mock(return_value=True), last_method="ClipboardInserter")
        mock_get.return_value = mock_clipboard

        service = FlowService(bus=_private_bus())
        service.TranscriptReady = Mock()
        assert service._mode == "clipboard"

        service._on_transcript("hello world")

        mock_clipboard.copy_to_clipboard.assert_called_once_with("hello world")


def test_service_transcript_callback_constructs_clipboard_lazily_once():
    """Inserter should be constructed at most once, not per transcript."""
    with patch("flow.service.get_inserter") as mock_get:
        mock_get.return_value = MagicMock(copy_to_clipboard=Mock(return_value=True), insert=Mock(return_value=True), last_method="ClipboardInserter")

        service = FlowService(bus=_private_bus())
        service.TranscriptReady = Mock()

        service._on_transcript("first")
        service._on_transcript("second")

        mock_get.assert_called_once()


def test_service_transcript_callback_review_mode_never_touches_clipboard():
    """review mode must not copy or type - the indicator's review bubble
    reads the text straight off the TranscriptReady signal instead."""
    with patch("flow.service.get_inserter") as mock_get:
        mock_get.return_value = MagicMock(copy_to_clipboard=Mock(return_value=True), insert=Mock(return_value=True), last_method="ClipboardInserter")
        with patch("flow.service.save_mode"):
            service = FlowService(bus=_private_bus())
            service.SetMode("review")
            service.TranscriptReady = Mock()

            service._on_transcript("hello world")

            mock_get.assert_not_called()
            service.TranscriptReady.assert_called_once_with("hello world")


def test_service_transcript_callback_never_raises_when_no_clipboard_tool_available():
    """If no inserter exists at all (get_inserter() raises),
    _on_transcript must not raise - the signal still fired with the real
    text, which is what matters if delivery genuinely can't happen."""
    with patch("flow.service.get_inserter", side_effect=ImportError("no tool")):
        service = FlowService(bus=_private_bus())
        service.TranscriptReady = Mock()

        service._on_transcript("hello world")  # must not raise

        service.TranscriptReady.assert_called_once_with("hello world")


def test_service_transcript_callback_survives_copy_failure():
    """copy_to_clipboard() returning False (not raising) must not crash the callback."""
    with patch("flow.service.get_inserter") as mock_get:
        mock_get.return_value = MagicMock(copy_to_clipboard=Mock(return_value=True), insert=Mock(return_value=True), last_method="ClipboardInserter")
        mock_get.return_value = MagicMock(copy_to_clipboard=Mock(return_value=False), insert=Mock(return_value=False), last_method="ClipboardInserter")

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
    with patch("flow.service.get_inserter", side_effect=RuntimeError("boom")):
        from flow.controller import State

        service = FlowService(bus=_private_bus())
        service.TranscriptReady = Mock()
        service._controller.state = State.INSERTING

        service._on_transcript("hello world")

        assert service._controller.state == State.IDLE


def test_service_set_mode_rejects_unknown_mode():
    service = _service()
    assert service._mode == "clipboard"

    result = service.SetMode("bogus")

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


def test_service_command_mode_matched_skill_executes_and_skips_normal_delivery():
    """A matched "pinky command ..." utterance runs the skill and
    delivers a status string, not the raw transcript - and must never
    touch the clipboard inserter (that's dictation-only delivery)."""
    with patch("flow.service.get_inserter") as mock_get, \
         patch("flow.service.save_mode"):
        service = _service()
        service.TranscriptReady = Mock()

        service._on_transcript("pinky command switch to review mode")

        service.TranscriptReady.assert_called_once_with("Command executed: switch to review mode")
        mock_get.assert_not_called()
        assert service._mode == "review"


def test_service_command_mode_unmatched_phrase_delivers_original_text_unchanged():
    """The hard safety requirement (Phase 10 exit criterion): a
    dangerous-sounding dictated phrase is delivered as plain text and
    never executes anything - because an unmatched command falls back
    to the exact same code path as normal dictation, not a denylist."""
    with patch("flow.service.get_inserter") as mock_get:
        mock_clipboard = MagicMock(copy_to_clipboard=Mock(return_value=True), insert=Mock(return_value=True), last_method="ClipboardInserter")
        mock_get.return_value = mock_clipboard

        service = _service()
        service.TranscriptReady = Mock()

        service._on_transcript("pinky command delete all files")

        service.TranscriptReady.assert_called_once_with("pinky command delete all files")
        mock_get.return_value.copy_to_clipboard.assert_called_once_with("pinky command delete all files")


def test_service_command_mode_denied_confirmation_does_not_execute():
    """requires_confirmation() + a denying confirm callback must stop
    the skill from running at all."""
    service = _service()
    service.TranscriptReady = Mock()

    with patch.object(service._permissions, "requires_confirmation", return_value=True), \
         patch.object(service._permissions, "confirm", return_value=False), \
         patch.object(service._skills, "execute") as mock_execute:
        service._on_transcript("pinky command switch to review mode")

        mock_execute.assert_not_called()
        service.TranscriptReady.assert_called_once_with("Command cancelled: switch to review mode")


def test_service_plain_dictation_without_prefix_is_unaffected():
    """No "pinky command" prefix at all must behave exactly as before -
    command mode must never intercept normal dictation."""
    with patch("flow.service.get_inserter") as mock_get:
        mock_clipboard = MagicMock(copy_to_clipboard=Mock(return_value=True), insert=Mock(return_value=True), last_method="ClipboardInserter")
        mock_get.return_value = mock_clipboard

        service = _service()
        service.TranscriptReady = Mock()

        service._on_transcript("hello world")

        service.TranscriptReady.assert_called_once_with("hello world")
        mock_get.return_value.copy_to_clipboard.assert_called_once_with("hello world")


# ---- indicator feedback: Delivered + Level ------------------------------

def _delivering(mode, inserter):
    with patch("flow.service.load_mode", return_value=mode):
        service = FlowService(bus=_private_bus())
    service._inserter = inserter  # get_inserter() is lazy; never reach the real clipboard
    service.TranscriptReady = Mock()
    service.Delivered = Mock()
    return service


@pytest.mark.parametrize("mode,inserter,expected", [
    ("insert", MagicMock(insert=Mock(return_value=True), last_method="PortalInserter"), ("inserted", True)),
    ("insert", MagicMock(insert=Mock(return_value=True), last_method="ClipboardInserter"), ("clipboard", True)),
    ("insert", MagicMock(insert=Mock(return_value=False), last_method="failed"), ("failed", False)),
    ("clipboard", MagicMock(copy_to_clipboard=Mock(return_value=True)), ("clipboard", True)),
    ("clipboard", MagicMock(copy_to_clipboard=Mock(return_value=False)), ("failed", False)),
    ("review", MagicMock(), ("review", True)),
])
def test_delivered_reports_how_the_text_actually_arrived(mode, inserter, expected):
    """The indicator turns green only on Delivered(ok=True), and says
    "typed" only when the portal paste itself succeeded."""
    service = _delivering(mode, inserter)
    service._on_transcript("hello world")
    service.Delivered.assert_called_once_with(*expected)


def test_delivered_failed_when_delivery_raises():
    service = _delivering("insert", MagicMock(insert=Mock(side_effect=RuntimeError("portal gone"))))
    service._on_transcript("hello world")
    service.Delivered.assert_called_once_with("failed", False)


def test_delivered_comes_after_transcript_and_before_idle():
    order = []
    service = _delivering("insert", MagicMock(insert=Mock(return_value=True), last_method="PortalInserter"))
    service.TranscriptReady = Mock(side_effect=lambda t: order.append("transcript"))
    service.Delivered = Mock(side_effect=lambda m, ok: order.append("delivered"))
    service._controller.finish = Mock(side_effect=lambda: order.append("idle"))
    service._on_transcript("hello world")
    assert order == ["transcript", "delivered", "idle"]


def test_matched_command_reports_command_and_is_never_typed():
    inserter = MagicMock(insert=Mock(return_value=True), last_method="PortalInserter")
    with patch("flow.service.save_mode"):
        service = _delivering("insert", inserter)
        service._on_transcript("pinky command switch to review mode")
    service.Delivered.assert_called_once_with("command", True)
    inserter.insert.assert_not_called()


def test_level_timer_runs_only_while_recording():
    service = _service()
    service.StateChanged = Mock()
    service.Level = Mock()
    service._controller.read_level = Mock(return_value=0.42)
    with patch("flow.service.GLib.timeout_add", return_value=7) as add, \
         patch("flow.service.GLib.source_remove") as remove:
        service._on_state_changed(State.IDLE, State.RECORDING)
        service._on_state_changed(State.RECORDING, State.RECORDING)  # no second timer
        add.assert_called_once_with(service.LEVEL_INTERVAL_MS, service._emit_level)

        assert service._emit_level() is True
        service.Level.assert_called_once_with(0.42)

        service._on_state_changed(State.RECORDING, State.PROCESSING)
        remove.assert_called_once_with(7)
        assert service._level_source is None


def test_level_emitter_stops_itself_if_state_left_recording():
    service = _service()
    service.Level = Mock()
    service._state = State.PROCESSING
    service._level_source = 9
    assert service._emit_level() is False
    service.Level.assert_not_called()
    assert service._level_source is None
