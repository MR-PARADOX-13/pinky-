"""Tests for FlowService D-Bus interface.

Skip if dbus-python not installed (optional for desktop use).
"""

from unittest.mock import Mock, patch, MagicMock
import pytest

try:
    import dbus
    from flow.service import FlowService
    from flow.controller import State
    HAS_DBUS = True
except ImportError:
    HAS_DBUS = False

pytestmark = pytest.mark.skipif(
    not HAS_DBUS,
    reason="dbus-python not installed (optional for desktop)",
)


def test_service_initializes_in_idle():
    """Service starts in idle state."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            service = FlowService()
            assert service._state == State.IDLE


def test_service_start_method():
    """Start() method delegates to controller."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            service = FlowService()
            service._controller.start = Mock(return_value=True)

            result = service.Start()

            assert result is True
            service._controller.start.assert_called_once()


def test_service_stop_method():
    """Stop() method delegates to controller."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            service = FlowService()
            service._controller.stop = Mock(return_value=True)

            result = service.Stop()

            assert result is True
            service._controller.stop.assert_called_once()


def test_service_cancel_method():
    """Cancel() method delegates to controller."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            service = FlowService()
            service._controller.cancel = Mock(return_value=True)

            result = service.Cancel()

            assert result is True
            service._controller.cancel.assert_called_once()


def test_service_toggle_method():
    """Toggle() method delegates to controller."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            service = FlowService()
            service._controller.toggle = Mock(return_value=True)

            result = service.Toggle()

            assert result is True
            service._controller.toggle.assert_called_once()


def test_service_get_state_property():
    """Get(interface, 'State') returns current state."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            service = FlowService()
            service._state = State.RECORDING

            state = service.Get(service.INTERFACE, "State")

            assert state == "recording"


def test_service_get_all_properties():
    """GetAll(interface) returns all properties."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            service = FlowService()
            service._state = State.PROCESSING

            props = service.GetAll(service.INTERFACE)

            assert props["State"] == "processing"


def test_service_get_unknown_property_raises():
    """Get() on unknown property raises DBusException."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            service = FlowService()

            try:
                service.Get(service.INTERFACE, "UnknownProperty")
                assert False, "Should have raised"
            except dbus.exceptions.DBusException as e:
                assert "Unknown property" in str(e)


def test_service_state_changed_callback():
    """StateChanged signal emitted when state changes."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            service = FlowService()
            service.StateChanged = Mock()

            service._on_state_changed(State.IDLE, State.RECORDING)

            assert service._state == State.RECORDING
            service.StateChanged.assert_called_once_with("idle", "recording")


def test_service_error_callback():
    """Error signal emitted on error."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            service = FlowService()
            service.Error = Mock()

            service._on_error("Test error")

            service.Error.assert_called_once_with("Test error")


def test_service_transcript_callback():
    """TranscriptReady signal emitted when transcription ready."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            with patch("flow.service.get_inserter") as mock_get_inserter:
                mock_get_inserter.return_value = MagicMock(insert=Mock(return_value=True))

                service = FlowService()
                service.TranscriptReady = Mock()

                service._on_transcript("hello world")

                service.TranscriptReady.assert_called_once_with("hello world")


def test_service_transcript_callback_inserts_the_text():
    """_on_transcript must actually call the inserter, not just signal -
    this is the real pipeline wiring, not the manual demo in
    flow/__main__.py."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            with patch("flow.service.get_inserter") as mock_get_inserter:
                mock_inserter = MagicMock(insert=Mock(return_value=True))
                mock_get_inserter.return_value = mock_inserter

                service = FlowService()
                service.TranscriptReady = Mock()

                service._on_transcript("hello world")

                mock_inserter.insert.assert_called_once_with("hello world")


def test_service_transcript_callback_constructs_inserter_lazily_once():
    """get_inserter() should be called at most once, not per transcript."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            with patch("flow.service.get_inserter") as mock_get_inserter:
                mock_get_inserter.return_value = MagicMock(insert=Mock(return_value=True))

                service = FlowService()
                service.TranscriptReady = Mock()

                service._on_transcript("first")
                service._on_transcript("second")

                mock_get_inserter.assert_called_once()


def test_service_transcript_callback_never_raises_when_no_inserter_available():
    """If no insertion method exists at all (get_inserter() raises),
    _on_transcript must not raise - the signal still fired with the real
    text, which is what matters if insertion genuinely can't happen."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            with patch("flow.service.get_inserter", side_effect=RuntimeError("no method")):
                service = FlowService()
                service.TranscriptReady = Mock()

                service._on_transcript("hello world")  # must not raise

                service.TranscriptReady.assert_called_once_with("hello world")


def test_service_transcript_callback_survives_insertion_failure():
    """insert() returning False (not raising) must not crash the callback."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            with patch("flow.service.get_inserter") as mock_get_inserter:
                mock_get_inserter.return_value = MagicMock(insert=Mock(return_value=False))

                service = FlowService()
                service.TranscriptReady = Mock()

                service._on_transcript("hello world")  # must not raise

                service.TranscriptReady.assert_called_once_with("hello world")


def test_service_set_property_raises():
    """Set() raises because properties are read-only."""
    with patch("flow.service.dbus.SessionBus"):
        with patch("flow.service.dbus.service.BusName"):
            service = FlowService()

            try:
                service.Set(service.INTERFACE, "State", "idle")
                assert False, "Should have raised"
            except dbus.exceptions.DBusException as e:
                assert "read-only" in str(e)
