"""Tests for FlowClient (the pinky-flow CLI's D-Bus client).

Nothing tested this file before - the Get()/state() bug (calling a
Properties-interface method through the io.github.pinky.Flow-bound
interface wrapper, which the real server rejects as UnknownMethod) was
only found by actually running the CLI against a live daemon (Step 3),
not by any test.

These use a real FlowService and a real FlowClient - both talk to the
same actual session bus daemon, so this is genuine integration
coverage, not mocked dbus internals. Two things that real round trip
needs, each discovered by hitting them, not anticipated in advance:

1. The server's GLib main loop must actually be pumping (in a
   background thread; service.run() can't be used here, it registers
   signal handlers, main-thread only) - otherwise an incoming method
   call never gets dispatched to the Python handler and the client's
   blocking call hangs forever.
2. Each test needs its own unique well-known bus name. A well-known
   name is one global resource per session bus, not scoped per
   connection like the object path - a second FlowService claiming the
   SAME name doesn't fail or get an independent copy, it silently
   queues behind whichever connection claimed it first, so every
   client in every later test kept resolving to the FIRST test's
   stale instance.

Skipped if dbus-python isn't installed (optional for desktop use).
"""

import threading
import uuid
from unittest.mock import Mock, MagicMock, patch

import pytest

try:
    import dbus
    from dbus.mainloop.glib import DBusGMainLoop
    from gi.repository import GLib
    from flow.service import FlowService
    from flow.cli import FlowClient
    HAS_DBUS = True
except ImportError:
    HAS_DBUS = False

pytestmark = pytest.mark.skipif(
    not HAS_DBUS,
    reason="dbus-python not installed (optional for desktop)",
)


@pytest.fixture
def running_service():
    """Yields (service, client_factory), where client_factory() returns
    a FlowClient already pointed at this test's uniquely-named service."""
    # D-Bus bus name segments can't start with a digit, and uuid4().hex
    # sometimes does - "t" prefix keeps this valid every time, not just
    # when we get lucky with a hex string starting a-f.
    bus_name = f"io.github.pinky.Flow.test.t{uuid.uuid4().hex}"

    with patch("flow.service.get_inserter") as mock_get:
        mock_get.return_value = MagicMock(copy_to_clipboard=Mock(return_value=True), insert=Mock(return_value=True), last_method="ClipboardInserter")
        service = FlowService(
            bus=dbus.SessionBus(private=True, mainloop=DBusGMainLoop()),
            bus_name=bus_name,
        )

        loop = GLib.MainLoop()
        thread = threading.Thread(target=loop.run, daemon=True)
        thread.start()

        try:
            yield service, lambda: FlowClient(bus_name=bus_name)
        finally:
            loop.quit()
            thread.join(timeout=2)


def test_state_reads_the_real_property(running_service):
    """The actual bug found in Step 3: state() called Get() through the
    wrong interface wrapper and got UnknownMethod from the real server."""
    _, make_client = running_service

    assert make_client().state() == "idle"


def test_start_delegates_to_the_real_service(running_service):
    service, make_client = running_service

    with patch.object(service._controller, "start", return_value=True) as mock_start:
        result = make_client().start()

        assert bool(result) is True
        mock_start.assert_called_once()


def test_stop_delegates_to_the_real_service(running_service):
    service, make_client = running_service

    with patch.object(service._controller, "stop", return_value=True) as mock_stop:
        result = make_client().stop()

        assert bool(result) is True
        mock_stop.assert_called_once()


def test_cancel_delegates_to_the_real_service(running_service):
    service, make_client = running_service

    with patch.object(service._controller, "cancel", return_value=True) as mock_cancel:
        result = make_client().cancel()

        assert bool(result) is True
        mock_cancel.assert_called_once()


def test_toggle_delegates_to_the_real_service(running_service):
    service, make_client = running_service

    with patch.object(service._controller, "toggle", return_value=True) as mock_toggle:
        result = make_client().toggle()

        assert bool(result) is True
        mock_toggle.assert_called_once()


def test_state_reflects_real_state_changes(running_service):
    from flow.controller import State

    service, make_client = running_service
    client = make_client()
    assert client.state() == "idle"

    service._on_state_changed(State.IDLE, State.RECORDING)

    assert client.state() == "recording"


def test_mode_reads_the_real_property(running_service):
    _, make_client = running_service

    assert make_client().mode() in ("clipboard","insert")


def test_set_mode_delegates_to_the_real_service(running_service):
    service, make_client = running_service

    with patch("flow.service.save_mode"):
        result = make_client().set_mode("review")

    assert bool(result) is True
    assert service._mode == "review"
    assert make_client().mode() == "review"


def test_set_mode_rejects_unknown_mode(running_service):
    _, make_client = running_service

    result = make_client().set_mode("bogus")

    assert bool(result) is False


def test_watch_registers_signal_receivers(running_service):
    """Regression: watch() called add_signal_receiver with interface=
    instead of dbus_interface=, which dbus-python rejects outright with
    TypeError('SignalMatch: unknown keyword argument interface') - so
    `pinky-flow watch` crashed before ever reaching loop.run(). Found
    while wiring the same call in flow/ui/window.py. GLib.MainLoop is
    mocked so this exercises the registration without blocking on the
    real loop."""
    _, make_client = running_service

    with patch("gi.repository.GLib.MainLoop") as mock_loop_cls:
        mock_loop_cls.return_value.run = Mock()
        make_client().watch()
