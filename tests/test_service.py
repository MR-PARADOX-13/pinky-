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
    with patch("flow.service.get_inserter") as mock_get_inserter:
        mock_get_inserter.return_value = MagicMock(insert=Mock(return_value=True))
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


def test_service_transcript_callback_inserts_the_text():
    """_on_transcript must actually call the inserter, not just signal -
    this is the real pipeline wiring, not the manual demo in
    flow/__main__.py."""
    with patch("flow.service.get_inserter") as mock_get_inserter:
        mock_inserter = MagicMock(insert=Mock(return_value=True))
        mock_get_inserter.return_value = mock_inserter

        service = FlowService(bus=_private_bus())
        service.TranscriptReady = Mock()

        service._on_transcript("hello world")

        mock_inserter.insert.assert_called_once_with("hello world")


def test_service_transcript_callback_constructs_inserter_lazily_once():
    """get_inserter() should be called at most once, not per transcript."""
    with patch("flow.service.get_inserter") as mock_get_inserter:
        mock_get_inserter.return_value = MagicMock(insert=Mock(return_value=True))

        service = FlowService(bus=_private_bus())
        service.TranscriptReady = Mock()

        service._on_transcript("first")
        service._on_transcript("second")

        mock_get_inserter.assert_called_once()


def test_service_transcript_callback_never_raises_when_no_inserter_available():
    """If no insertion method exists at all (get_inserter() raises),
    _on_transcript must not raise - the signal still fired with the real
    text, which is what matters if insertion genuinely can't happen."""
    with patch("flow.service.get_inserter", side_effect=RuntimeError("no method")):
        service = FlowService(bus=_private_bus())
        service.TranscriptReady = Mock()

        service._on_transcript("hello world")  # must not raise

        service.TranscriptReady.assert_called_once_with("hello world")


def test_service_transcript_callback_survives_insertion_failure():
    """insert() returning False (not raising) must not crash the callback."""
    with patch("flow.service.get_inserter") as mock_get_inserter:
        mock_get_inserter.return_value = MagicMock(insert=Mock(return_value=False))

        service = FlowService(bus=_private_bus())
        service.TranscriptReady = Mock()

        service._on_transcript("hello world")  # must not raise

        service.TranscriptReady.assert_called_once_with("hello world")
