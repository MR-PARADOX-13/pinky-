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
        from dbus.mainloop.glib import DBusGMainLoop

        # Must happen before dbus.SessionBus() below, which - like most
        # dbus-python connections - is a shared, process-wide singleton:
        # the mainloop is attached when that connection is first opened,
        # not retroactively. watch() used to call this too late (after
        # __init__ had already opened the connection with no mainloop),
        # so add_signal_receiver always raised "must be attached to a
        # main loop" from a cold process.
        DBusGMainLoop(set_as_default=True)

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
        """Get current output mode ("clipboard", "insert" or "review")."""
        return self.properties.Get(self.INTERFACE, "Mode")

    def set_mode(self, mode: str) -> bool:
        """Switch output mode. Returns False for an unrecognized mode."""
        return self.service.SetMode(mode)

    def paste_original(self) -> str:
        """Swap the last dictation for its unformatted transcript."""
        return str(self.service.PasteOriginal())

    def watch(self, timeout: int = 0):
        """Watch for signals until timeout or Ctrl+C.

        Args:
            timeout: seconds to watch (0 = forever)
        """
        from gi.repository import GLib

        # Mainloop is attached in __init__, before self.bus was opened.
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
            dbus_interface=self.INTERFACE,
        )

        self.bus.add_signal_receiver(
            on_error,
            signal_name="Error",
            bus_name=self.BUS_NAME,
            path=self.OBJECT_PATH,
            dbus_interface=self.INTERFACE,
        )

        self.bus.add_signal_receiver(
            on_transcript,
            signal_name="TranscriptReady",
            bus_name=self.BUS_NAME,
            path=self.OBJECT_PATH,
            dbus_interface=self.INTERFACE,
        )

        if timeout > 0:
            GLib.timeout_add_seconds(timeout, loop.quit)

        try:
            loop.run()
        except KeyboardInterrupt:
            print("Stopped watching.")


def _run_models_command(args) -> None:
    """`pinky-flow models ...`: filesystem-only, no D-Bus/service needed
    (flow/models/manager.py), same reasoning as `diagnose`."""
    from flow.models.manager import (
        CATALOG,
        delete,
        download,
        get_active,
        is_downloaded,
        set_active,
    )

    command = args.models_command
    if not command or command == "list":
        active = get_active()
        for name, entry in CATALOG.items():
            marker = "*" if name == active else " "
            status = "downloaded" if is_downloaded(name) else "not downloaded"
            print(f"{marker} {name:<16} ~{entry.approx_size_mb} MB  {entry.language:<12} {status}")
        return

    if command == "download":
        print(f"Downloading {args.name}...")

        def progress(done, total):
            if total:
                pct = int(done * 100 / total)
                print(f"\r{pct}% ({done}/{total} bytes)", end="", file=sys.stderr)
            else:
                print(f"\r{done} bytes", end="", file=sys.stderr)

        path = download(args.name, progress=progress)
        print(file=sys.stderr)
        print(f"Done: {path}")
    elif command in ("delete", "use"):
        try:
            if command == "delete":
                delete(args.name)
            else:
                set_active(args.name)
        except ValueError as error:
            print(f"Error: {error}", file=sys.stderr)
            sys.exit(2)
        if command == "delete":
            print(f"Deleted {args.name}")
            return
        print(f"Active model: {args.name or '(cleared - using config.WHISPER_MODEL)'}")


INSERT_TEST_TEXT = "Pinky test: héllo ✓ — https://example.com/a_b?x=1 `code` \"quotes\"\nsecond line"


def _run_setup_insert(args) -> int:
    from config import INSERT_TOKEN_PATH
    from flow.insert.portal import PortalInserter

    if args.revoke:
        INSERT_TOKEN_PATH.unlink(missing_ok=True)
        print("Automatic typing permission forgotten. Insert mode now falls back to the clipboard.")
        return 0
    inserter = PortalInserter()
    if not args.test:
        print("Approve the desktop's \"Remote desktop\" / \"Allow input\" dialog (keyboard only, remembered)...")
        try:
            inserter.setup()
        except Exception as error:
            print(f"Not enabled: {error}", file=sys.stderr)
            return 1
        print("Automatic typing enabled. Switch to it with: pinky-flow mode insert")
        print("Check it with: pinky-flow setup-insert --test")
        return 0
    import time

    print("Focus a text field now; pasting a test line in 5 seconds...")
    time.sleep(5)
    if inserter.insert(INSERT_TEST_TEXT):
        print("Sent. Compare what appeared with:")
        print(INSERT_TEST_TEXT)
        return 0
    print(f"Not inserted: {inserter.last_failure}", file=sys.stderr)
    return 1


def _run_setup_hotkey(args) -> int:
    from config import HOTKEY_DEFAULT_TRIGGER
    from flow.hotkeys import gnome

    accel = args.accel or HOTKEY_DEFAULT_TRIGGER
    if gnome.parse(accel) is None:
        print(f"Not a valid shortcut: {accel!r} (example: '<Super><Alt>d')", file=sys.stderr)
        return 2
    try:
        conflicts = gnome.find_conflicts(accel)
        if conflicts and not args.force:
            print(f"{accel} is already used by:", file=sys.stderr)
            for conflict in conflicts:
                print(f"  - {conflict}", file=sys.stderr)
            print("Pick another key, or pass --force.", file=sys.stderr)
            return 1
        gnome.install(accel)
    except Exception as error:
        print(f"Could not set the shortcut ({error}).", file=sys.stderr)
        print("Add it by hand: Settings > Keyboard > View and Customize Shortcuts > Custom Shortcuts,", file=sys.stderr)
        print(f"command: {gnome.TOGGLE_COMMAND}", file=sys.stderr)
        return 1
    print(f"{accel} now starts/stops dictation (needs the Pinky Flow service running).")
    return 0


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
    subparsers.add_parser(
        "paste-original",
        help="Replace the last dictation with the unformatted transcript (or copy it)",
    )

    mode_parser = subparsers.add_parser("mode", help="Get or set the output mode")
    mode_parser.add_argument(
        "value",
        nargs="?",
        choices=["clipboard", "insert", "review"],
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

    models_parser = subparsers.add_parser(
        "models", help="Manage STT models (no D-Bus/service required)"
    )
    models_sub = models_parser.add_subparsers(dest="models_command")
    models_sub.add_parser("list", help="List the catalog with download/active status")
    for action in ("download", "delete"):
        p = models_sub.add_parser(action, help=f"{action.capitalize()} a model")
        p.add_argument("name")
    use_parser = models_sub.add_parser("use", help="Set the active model (omit name to clear)")
    use_parser.add_argument("name", nargs="?", default=None)

    insert_parser = subparsers.add_parser(
        "setup-insert", help="Allow automatic typing (shows the desktop's permission dialog once)"
    )
    insert_parser.add_argument("--revoke", action="store_true", help="Forget the saved permission")
    insert_parser.add_argument("--test", action="store_true", help="Paste a test line into the focused window after 5 s")

    hotkey_parser = subparsers.add_parser(
        "setup-hotkey", help="Bind a GNOME shortcut to start/stop dictation (checks for conflicts)"
    )
    hotkey_parser.add_argument("accel", nargs="?", default=None, help="GTK accelerator, e.g. '<Super><Alt>d'")
    hotkey_parser.add_argument("--force", action="store_true", help="Bind even if the key is already used")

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

    if args.command == "models":
        _run_models_command(args)
        return

    if args.command == "setup-hotkey":
        sys.exit(_run_setup_hotkey(args))

    if args.command == "setup-insert":
        sys.exit(_run_setup_insert(args))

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
        elif args.command == "paste-original":
            print({
                "replaced": "Replaced the last dictation with the original transcript",
                "clipboard": "Original transcript copied to the clipboard",
                "unchanged": "Nothing to do: formatting did not change the last dictation",
                "unavailable": "No recent dictation to restore",
            }.get(client.paste_original(), "Paste original failed"))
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
