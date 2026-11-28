"""
Pinky Flow D-Bus service: io.github.pinky.Flow

Exposes the FlowController as a D-Bus service so it can be controlled
from hotkeys, CLI, and GUI.

Methods: Start, Stop, Cancel, Toggle
Properties: State
Signals: StateChanged, Error, TranscriptReady

Usage:
    service = FlowService()
    service.run()  # Blocks until SIGTERM or D-Bus disconnect
"""

import sys
import signal
from typing import Optional

import dbus
from dbus.service import Object, method, signal as dbus_signal
from dbus.mainloop.glib import DBusGMainLoop, threads_init
from gi.repository import GLib

from flow.controller import FlowController, State
from flow.insert import get_inserter


class FlowService(Object):
    """D-Bus service for Pinky Flow dictation engine."""

    # D-Bus interface and path
    BUS_NAME = "io.github.pinky.Flow"
    OBJECT_PATH = "/io/github/pinky/Flow"
    INTERFACE = "io.github.pinky.Flow"

    def __init__(self, bus: Optional[dbus.Bus] = None, bus_name: Optional[str] = None):
        """
        Args:
            bus: D-Bus session bus (None = connect automatically)
            bus_name: well-known name override (None = BUS_NAME). A
                well-known name is a single global resource on the whole
                session bus, not scoped per-connection like the object
                path is - a second claimant doesn't fail or get its own
                independent copy, it silently queues behind whichever
                connection claimed it first. Tests that make a real D-Bus
                round trip (not just calling methods on the Python object
                directly) must each use a unique name here, or they will
                all resolve to whichever instance claimed BUS_NAME first.
        """
        self.bus_name_str = bus_name or self.BUS_NAME
        # The GLib main loop must be attached at connection time, not
        # later in run() - by the time run() called DBusGMainLoop(), the
        # SessionBus() connection below already existed with no main loop,
        # and exporting an Object onto it raised RuntimeError. Passing
        # mainloop= explicitly (rather than set_as_default + relying on
        # SessionBus() picking up global state) also avoids that global
        # state leaking between multiple FlowService instances, e.g. in
        # tests.
        self.bus = bus or dbus.SessionBus(mainloop=DBusGMainLoop())
        claimed_name = dbus.service.BusName(self.bus_name_str, bus=self.bus)

        Object.__init__(self, claimed_name, self.OBJECT_PATH)

        self._controller = FlowController(
            on_state_changed=self._on_state_changed,
            on_error=self._on_error,
            on_transcript=self._on_transcript,
        )
        self._state = State.IDLE
        self._inserter = None  # lazy: constructed on first transcript

        # Event loop
        self._loop: Optional[GLib.MainLoop] = None

    # ============================================================
    # D-Bus Methods
    # ============================================================

    @method(INTERFACE, in_signature="", out_signature="b")
    def Start(self) -> bool:
        """Begin recording. Returns True if started, False if already recording."""
        return self._controller.start()

    @method(INTERFACE, in_signature="", out_signature="b")
    def Stop(self) -> bool:
        """Finish recording and transcribe. Returns True if completed."""
        return self._controller.stop()

    @method(INTERFACE, in_signature="", out_signature="b")
    def Cancel(self) -> bool:
        """Discard current recording and return to idle."""
        return self._controller.cancel()

    @method(INTERFACE, in_signature="", out_signature="b")
    def Toggle(self) -> bool:
        """Start if idle, stop if recording."""
        return self._controller.toggle()

    # ============================================================
    # D-Bus Properties
    # ============================================================

    @dbus.service.method(
        dbus.PROPERTIES_IFACE,
        in_signature="ss",
        out_signature="v",
    )
    def Get(self, interface: str, property_name: str):
        """Get property value."""
        if interface != self.INTERFACE:
            raise dbus.exceptions.DBusException(
                f"Unknown interface: {interface}"
            )

        if property_name == "State":
            return self._state.value
        raise dbus.exceptions.DBusException(
            f"Unknown property: {property_name}"
        )

    @dbus.service.method(
        dbus.PROPERTIES_IFACE,
        in_signature="s",
        out_signature="a{sv}",
    )
    def GetAll(self, interface: str):
        """Get all properties."""
        if interface != self.INTERFACE:
            raise dbus.exceptions.DBusException(
                f"Unknown interface: {interface}"
            )

        return {
            "State": dbus.String(self._state.value),
        }

    @dbus.service.method(
        dbus.PROPERTIES_IFACE,
        in_signature="ssv",
        out_signature="",
    )
    def Set(self, interface: str, property_name: str, value):
        """Properties are read-only."""
        raise dbus.exceptions.DBusException(
            "Property is read-only"
        )

    # ============================================================
    # D-Bus Signals
    # ============================================================

    @dbus_signal(INTERFACE, signature="ss")
    def StateChanged(self, old_state: str, new_state: str):
        """Emitted when state changes."""
        pass

    @dbus_signal(INTERFACE, signature="s")
    def Error(self, message: str):
        """Emitted on error."""
        pass

    @dbus_signal(INTERFACE, signature="s")
    def TranscriptReady(self, text: str):
        """Emitted when transcription completes."""
        pass

    # ============================================================
    # Callbacks from FlowController
    # ============================================================

    def _on_state_changed(self, old_state: State, new_state: State):
        """Controller state changed."""
        self._state = new_state
        self.StateChanged(old_state.value, new_state.value)

    def _on_error(self, message: str):
        """Controller error."""
        self.Error(message)

    def _on_transcript(self, text: str):
        """Transcription ready: insert it, then signal regardless of
        whether insertion succeeded - TranscriptReady always carries the
        real transcript so a listening client/log has it either way."""
        self.TranscriptReady(text)

        try:
            if self._inserter is None:
                self._inserter = get_inserter()

            success = self._inserter.insert(text)
            method_name = type(self._inserter).__name__
            status = "inserted" if success else "insertion failed, see above"
            print(f"[{method_name}] {status}: {text!r}", file=sys.stderr)
        except Exception as error:
            print(f"No insertion method available ({error}): {text!r}", file=sys.stderr)

    # ============================================================
    # Main Loop
    # ============================================================

    def run(self):
        """Block and serve requests until SIGTERM or D-Bus disconnect.
        The main loop is already attached to self.bus (see __init__)."""
        threads_init()

        self._loop = GLib.MainLoop()

        # Graceful shutdown on signals
        def on_signal(signum, frame):
            print(f"Received signal {signum}, shutting down...")
            self._loop.quit()

        signal.signal(signal.SIGTERM, on_signal)
        signal.signal(signal.SIGINT, on_signal)

        print(f"Pinky Flow service listening on {self.BUS_NAME}")
        try:
            self._loop.run()
        except KeyboardInterrupt:
            pass
        finally:
            self._controller.cancel()
            print("Service stopped.")

    def quit(self):
        """Stop the main loop."""
        if self._loop:
            self._loop.quit()


def main():
    """Entry point: pinky-flow command."""
    service = FlowService()
    service.run()


if __name__ == "__main__":
    main()
