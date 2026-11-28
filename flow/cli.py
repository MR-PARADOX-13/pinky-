"""
CLI client for Pinky Flow D-Bus service.

Usage:
    pinky-flow start       Start recording
    pinky-flow stop        Stop recording and transcribe
    pinky-flow cancel      Discard recording
    pinky-flow toggle      Start if idle, stop if recording
    pinky-flow state       Print current state
    pinky-flow watch       Watch for state/error/transcript signals
    pinky-flow diagnose    Hardware + backend report, no D-Bus required

dbus-python/PyGObject are imported lazily (inside FlowClient), not at
module level: `diagnose` is a hardware/backend probe unrelated to D-Bus
and must work even when those optional packages aren't installed.
"""

import sys
import argparse
from typing import Optional


class FlowClient:
    """CLI client for FlowService."""

    BUS_NAME = "io.github.pinky.Flow"
    OBJECT_PATH = "/io/github/pinky/Flow"
    INTERFACE = "io.github.pinky.Flow"

    def __init__(self, start_service: bool = False, bus_name: Optional[str] = None):
        """
        Args:
            start_service: if True and service not running, start it
            bus_name: well-known name override (None = BUS_NAME). See
                FlowService.__init__'s docstring - tests connecting to a
                non-default FlowService instance must pass the same name
                that instance was given.
        """
        import dbus
        from dbus.exceptions import DBusException

        self.bus = dbus.SessionBus()
        self.service = None
        self.properties = None

        try:
            obj = self.bus.get_object(bus_name or self.BUS_NAME, self.OBJECT_PATH)
            self.service = dbus.Interface(obj, self.INTERFACE)
            # Get/GetAll/Set live on the standard Properties interface, not
            # io.github.pinky.Flow - calling them through `self.service`
            # sends interface_name=io.github.pinky.Flow in the D-Bus
            # message, which the server rejects as UnknownMethod since
            # those three are registered under dbus.PROPERTIES_IFACE.
            self.properties = dbus.Interface(obj, dbus_interface=dbus.PROPERTIES_IFACE)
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
        return self.properties.Get(self.INTERFACE, "State")

    def mode(self) -> str:
        """Get current output mode ("clipboard" or "review")."""
        return self.properties.Get(self.INTERFACE, "Mode")

    def set_mode(self, mode: str) -> bool:
        """Switch output mode. Returns False for an unrecognized mode."""
        return self.service.SetMode(mode)

    def watch(self, timeout: int = 0):
        """Watch for signals until timeout or Ctrl+C.

        Args:
            timeout: seconds to watch (0 = forever)
        """
        from gi.repository import GLib
        from dbus.mainloop.glib import DBusGMainLoop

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
    subparsers.add_parser("state", help="Print current state and output mode")

    mode_parser = subparsers.add_parser("mode", help="Get or set the output mode")
    mode_parser.add_argument(
        "value",
        nargs="?",
        choices=["clipboard", "review"],
        help="New mode (omit to print the current one)",
    )

    watch_parser = subparsers.add_parser("watch", help="Watch for signals")
    watch_parser.add_argument(
        "-t",
        "--timeout",
        type=int,
        default=0,
        help="Timeout in seconds (0 = forever)",
    )

    diagnose_parser = subparsers.add_parser(
        "diagnose", help="Hardware + backend report (no D-Bus/service required)"
    )
    diagnose_parser.add_argument(
        "--json", action="store_true", help="Output machine-readable JSON"
    )
    diagnose_parser.add_argument(
        "--model", default=None, help="Model size to benchmark (default: auto-recommended)"
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    if args.command == "diagnose":
        from flow.stt.diagnose import run_diagnosis, format_report
        import json as json_module

        report = run_diagnosis(model_size=args.model, as_json=args.json)
        print(json_module.dumps(report, indent=2) if args.json else format_report(report))
        return

    from dbus.exceptions import DBusException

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
            print(f"{client.state()} (mode: {client.mode()})")
        elif args.command == "mode":
            if args.value is None:
                print(client.mode())
            else:
                result = client.set_mode(args.value)
                print(f"Mode set to {args.value}" if result else "Failed to set mode")
        elif args.command == "watch":
            client.watch(timeout=args.timeout)
    except DBusException as e:
        print(f"D-Bus error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
