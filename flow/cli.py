"""
CLI client for Pinky Flow D-Bus service.

Usage:
    pinky-flow start       Start recording
    pinky-flow stop        Stop recording and transcribe
    pinky-flow cancel      Discard recording
    pinky-flow toggle      Start if idle, stop if recording
    pinky-flow state       Print current state
    pinky-flow watch       Watch for state/error/transcript signals
"""

import sys
import argparse
from typing import Optional

import dbus
from dbus.exceptions import DBusException
from gi.repository import GLib
from dbus.mainloop.glib import DBusGMainLoop


class FlowClient:
    """CLI client for FlowService."""

    BUS_NAME = "io.github.pinky.Flow"
    OBJECT_PATH = "/io/github/pinky/Flow"
    INTERFACE = "io.github.pinky.Flow"

    def __init__(self, start_service: bool = False):
        """
        Args:
            start_service: if True and service not running, start it
        """
        self.bus = dbus.SessionBus()
        self.service = None

        try:
            obj = self.bus.get_object(self.BUS_NAME, self.OBJECT_PATH)
            self.service = dbus.Interface(obj, self.INTERFACE)
        except DBusException as e:
            if start_service:
                print("Service not running, starting...", file=sys.stderr)
                # Could spawn service here, but for now just fail
                raise
            raise

    def start(self) -> bool:
        """Start recording."""
        return self.service.Start()

    def stop(self) -> bool:
        """Stop recording."""
        return self.service.Stop()

    def cancel(self) -> bool:
        """Cancel recording."""
        return self.service.Cancel()

    def toggle(self) -> bool:
        """Toggle recording."""
        return self.service.Toggle()

    def state(self) -> str:
        """Get current state."""
        return self.service.Get(self.INTERFACE, "State")

    def watch(self, timeout: int = 0):
        """Watch for signals until timeout or Ctrl+C.

        Args:
            timeout: seconds to watch (0 = forever)
        """
        DBusGMainLoop(set_as_default=True)
        loop = GLib.MainLoop()

        def on_state_changed(old, new):
            print(f"State: {old} → {new}")

        def on_error(msg):
            print(f"Error: {msg}")

        def on_transcript(text):
            print(f"Transcript: {text}")

        self.bus.add_signal_receiver(
            on_state_changed,
            signal_name="StateChanged",
            bus_name=self.BUS_NAME,
            path=self.OBJECT_PATH,
            interface=self.INTERFACE,
        )

        self.bus.add_signal_receiver(
            on_error,
            signal_name="Error",
            bus_name=self.BUS_NAME,
            path=self.OBJECT_PATH,
            interface=self.INTERFACE,
        )

        self.bus.add_signal_receiver(
            on_transcript,
            signal_name="TranscriptReady",
            bus_name=self.BUS_NAME,
            path=self.OBJECT_PATH,
            interface=self.INTERFACE,
        )

        if timeout > 0:
            GLib.timeout_add_seconds(timeout, loop.quit)

        try:
            loop.run()
        except KeyboardInterrupt:
            print("Stopped watching.")


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Control Pinky Flow dictation engine",
        prog="pinky-flow",
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    subparsers.add_parser("start", help="Start recording")
    subparsers.add_parser("stop", help="Stop recording and transcribe")
    subparsers.add_parser("cancel", help="Discard recording")
    subparsers.add_parser("toggle", help="Start if idle, stop if recording")
    subparsers.add_parser("state", help="Print current state")

    watch_parser = subparsers.add_parser("watch", help="Watch for signals")
    watch_parser.add_argument(
        "-t",
        "--timeout",
        type=int,
        default=0,
        help="Timeout in seconds (0 = forever)",
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        client = FlowClient()
    except DBusException as e:
        print(f"Error: Could not connect to Pinky Flow service: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        if args.command == "start":
            result = client.start()
            print("Recording started" if result else "Failed to start recording")
        elif args.command == "stop":
            result = client.stop()
            print("Recording stopped" if result else "Failed to stop recording")
        elif args.command == "cancel":
            result = client.cancel()
            print("Recording cancelled" if result else "Failed to cancel")
        elif args.command == "toggle":
            result = client.toggle()
            print("Toggle OK" if result else "Toggle failed")
        elif args.command == "state":
            state = client.state()
            print(state)
        elif args.command == "watch":
            client.watch(timeout=args.timeout)
    except DBusException as e:
        print(f"D-Bus error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
