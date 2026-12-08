"""
Pinky Flow D-Bus service: io.github.pinky.Flow

Exposes the FlowController as a D-Bus service so it can be controlled
from hotkeys, CLI, and GUI.

Methods: Start, Stop, Cancel, Toggle, SetMode, PasteOriginal
Properties: State
Signals: StateChanged, Error, TranscriptReady

Usage:
    service = FlowService()
    service.run()  # Blocks until SIGTERM or D-Bus disconnect
"""

import sys
import threading
import time
import signal
from typing import Optional

import dbus
from dbus.service import Object, method, signal as dbus_signal
from dbus.mainloop.glib import DBusGMainLoop, threads_init
from gi.repository import GLib

from config import HOTKEY_DEBOUNCE_SECONDS, HOTKEY_ENABLE_PORTAL
from core.permissions import PermissionManager
from flow.commands import build_default_skills, match_skill, split_command
from flow.controller import FlowController, State
from flow.insert import get_inserter
from flow.insert import focus
from flow.hotkeys import get_hotkey_manager
from flow.hotkeys.status import write_status
from flow.mode import load_mode, save_mode, VALID_MODES


class FlowService(Object):
    """D-Bus service for Pinky Flow dictation engine."""

    # D-Bus interface and path
    BUS_NAME = "io.github.pinky.Flow"
    OBJECT_PATH = "/io/github/pinky/Flow"
    INTERFACE = "io.github.pinky.Flow"

    def __init__(
        self,
        bus: Optional[dbus.Bus] = None,
        bus_name: Optional[str] = None,
        enable_hotkey: bool = False,
        hotkey_manager=None,
    ):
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
            enable_hotkey: if True, register a global shortcut at
                startup. Off by default so constructing a FlowService in
                tests never touches the real xdg-desktop-portal on
                whatever session bus they happen to be running against -
                only the real `main()` entry point turns it on.
            hotkey_manager: inject a HotkeyManager (e.g. a mock in
                tests) instead of using get_hotkey_manager()'s real
                portal/CLI-fallback choice.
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
            run_on_main=GLib.idle_add,  # auto-stops and results arrive from other threads
            run_in_background=lambda fn, *args: threading.Thread(
                target=fn, args=args, name="flow-transcribe", daemon=True).start(),
        )
        self._state = State.IDLE
        self._level_source = None
        self._inserter = None  # lazy: constructed on first auto-delivery transcript
        self._original = None  # last dictation for PasteOriginal; memory only
        self._original_timer = None
        self._mode = load_mode()
        self._skills = build_default_skills(self)
        self._permissions = PermissionManager(confirm_callback=self._confirm_command)

        self._hotkey_manager = None
        self._last_hotkey_toggle_at = 0.0
        if enable_hotkey:
            self._register_hotkey(hotkey_manager)

        # Event loop
        self._loop: Optional[GLib.MainLoop] = None

    def _register_hotkey(self, hotkey_manager=None) -> None:
        """Best-effort: wires a global shortcut to Toggle(). Logs and
        leaves the service running either way - `pinky-flow toggle`
        bound to a desktop custom shortcut always works as a fallback
        (see scripts/flow/install-hotkey-fallback.sh)."""
        fallback_msg = (
            "bind `pinky-flow toggle` to a custom shortcut instead "
            "(see scripts/flow/install-hotkey-fallback.sh)"
        )
        try:
            self._hotkey_manager = hotkey_manager or get_hotkey_manager(prefer_portal=HOTKEY_ENABLE_PORTAL)
            ok = self._hotkey_manager.register("toggle", self._on_hotkey_toggle)
            trigger = self._hotkey_manager.trigger_name if ok else "none"
            bound_key = self._hotkey_manager.describe("toggle") if ok else None
            write_status(trigger, bound_key)
            if ok:
                print(
                    f"Hotkey registered via {trigger}: {bound_key or '(binding pending)'}",
                    file=sys.stderr,
                )
            else:
                print(f"Hotkey registration failed; {fallback_msg}.", file=sys.stderr)
        except Exception as error:
            self._hotkey_manager = None
            write_status("none", None)
            print(f"No hotkey backend available ({error}); {fallback_msg}.", file=sys.stderr)

    def _on_hotkey_toggle(self) -> None:
        """Debounced Toggle(): ignores a second firing within
        HOTKEY_DEBOUNCE_SECONDS of the last one (key repeat / duplicate
        portal delivery). The controller's own toggle() already no-ops
        while PROCESSING/INSERTING, so this only needs to guard against
        a double-tap landing faster than that."""
        now = time.monotonic()
        if now - self._last_hotkey_toggle_at < HOTKEY_DEBOUNCE_SECONDS:
            return
        self._last_hotkey_toggle_at = now
        self.Toggle()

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

    @method(INTERFACE, in_signature="", out_signature="s")
    def PasteOriginal(self) -> str:
        """Recover the last dictation's unformatted transcript.

        - "clipboard": the original was copied to the clipboard (the default
          way, and the fallback whenever in-place replacement is off or
          cannot be verified).
        - "replaced": with the experimental paste_original_in_place setting,
          the typed text was verified and replaced in the same focused field.
        - "partial": the in-place attempt changed the field but could not be
          verified; the original was also copied - check the field.
        - "unchanged": formatting changed nothing.
        - "unavailable": nothing kept (setting off, expired, new dictation,
          busy) or the copy failed.
        Never types into whatever happens to be focused now.
        """
        last = self._original
        if last is None or self._state != State.IDLE:
            return "unavailable"
        if last["raw"] == last["final"]:
            return "unchanged"
        outcome = "untouched"
        if (last["delivered"] == "inserted" and last["final"] is not None
                and self._controller.settings.current()["paste_original_in_place"]):
            outcome = focus.replace_before_caret(last["target"], last["final"], last["raw"])
            if outcome == "replaced":
                last["final"] = last["raw"]
                return "replaced"
        try:
            if self._inserter is None:
                self._inserter = get_inserter()
            copied = self._inserter.copy_to_clipboard(last["raw"])
        except Exception as error:
            print(f"Paste original failed ({error})", file=sys.stderr)
            copied = False
        if outcome == "partial":
            last["final"] = None  # never attempt in place again on an unknown field
            return "partial"
        return "clipboard" if copied else "unavailable"

    def _keep_original(self, final: str, delivered: str) -> None:
        result = self._controller.last_result
        settings = self._controller.settings.current()
        self._forget_original()
        if result is None or result.final != final or not settings["keep_original"]:
            return
        self._original = {
            "raw": result.raw.strip(),
            "final": final,
            "delivered": delivered,
            "target": focus.focused() if delivered == "inserted" else None,
        }
        self._original_timer = GLib.timeout_add_seconds(settings["original_seconds"], self._original_expired)

    def _original_expired(self) -> bool:
        self._original_timer = None
        self._original = None
        return False

    def _forget_original(self) -> None:
        self._original = None
        if self._original_timer is not None:
            GLib.source_remove(self._original_timer)
            self._original_timer = None

    @method(INTERFACE, in_signature="s", out_signature="b")
    def SetMode(self, mode: str) -> bool:
        """Switch output mode ("clipboard" or "review"). Returns False
        for an unrecognized mode, leaving the current mode unchanged."""
        if mode not in VALID_MODES:
            return False
        save_mode(mode)
        self._mode = mode
        self.ModeChanged(mode)
        return True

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
        if property_name == "Mode":
            return self._mode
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
            "Mode": dbus.String(self._mode),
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

    @dbus_signal(INTERFACE, signature="sb")
    def Delivered(self, method: str, ok: bool):
        """After each transcript: how it was delivered ("inserted",
        "clipboard", "review", "command", "failed") and whether it worked.
        The indicator shows success only on this, never on a timer."""
        pass

    @dbus_signal(INTERFACE, signature="d")
    def Level(self, level: float):
        """Microphone level 0..1, ~15 times a second, only while recording.
        A number only - no audio is ever sent."""
        pass

    @dbus_signal(INTERFACE, signature="s")
    def ModeChanged(self, mode: str):
        """Emitted when the output mode changes."""
        pass

    # ============================================================
    # Callbacks from FlowController
    # ============================================================

    LEVEL_INTERVAL_MS = 66

    def _on_state_changed(self, old_state: State, new_state: State):
        """Controller state changed."""
        self._state = new_state
        self.StateChanged(old_state.value, new_state.value)
        if new_state == State.RECORDING:
            self._forget_original()
        if new_state == State.RECORDING and self._level_source is None:
            self._level_source = GLib.timeout_add(self.LEVEL_INTERVAL_MS, self._emit_level)
        elif new_state != State.RECORDING and self._level_source is not None:
            GLib.source_remove(self._level_source)
            self._level_source = None

    def _emit_level(self) -> bool:
        if self._state != State.RECORDING:
            self._level_source = None
            return False
        self.Level(self._controller.read_level())
        return True

    def _on_error(self, message: str):
        """Controller error."""
        self.Error(message)

    def _on_transcript(self, text: str):
        """Transcription ready: check for a command-mode utterance
        (flow/commands.py), then signal and deliver the result per the
        current output mode. TranscriptReady always carries the real
        transcript regardless of mode or delivery outcome, so a
        listening client (the GNOME Shell indicator, `pinky-flow
        watch`) always has it either way.

        clipboard mode copies it automatically; review mode does
        nothing here - the indicator's review bubble reads the text
        straight off this same signal and copies on demand via its own
        Copy button. Either way, finish() must run after so the state
        machine returns to idle and the next toggle can start a new
        recording - the controller stays at INSERTING until told this
        delivery step is done.
        """
        command_text = split_command(text)
        if command_text is not None:
            result = self._run_command(command_text)
            if result is not None:
                # A matched command's status is shown, never typed/copied
                # into the user's app as if it had been dictated.
                self.TranscriptReady(result)
                self.Delivered("command", not result.startswith(("Command failed", "Command cancelled")))
                self._controller.finish()
                return
            # else: unmatched - fall through and deliver the ORIGINAL
            # text below, completely unchanged. This (not any denylist)
            # is what guarantees a phrase like "pinky command delete
            # all files" can never execute anything: no match means no
            # different code path at all, just normal dictation delivery.

        self.TranscriptReady(text)

        delivered, ok = "failed", False
        try:
            if self._mode in ("clipboard", "insert"):
                if self._inserter is None:
                    self._inserter = get_inserter()
                if self._mode == "clipboard":
                    success = self._inserter.copy_to_clipboard(text)
                    delivered, ok = "clipboard", success
                    status = "copied" if success else "copy failed, see above"
                    print(f"[clipboard] {status} ({len(text)} chars)", file=sys.stderr)
                else:
                    success = self._inserter.insert(text)
                    method = getattr(self._inserter, "last_method", "unknown")
                    delivered = "inserted" if method == "PortalInserter" else "clipboard"
                    ok = success
                    status = f"delivered via {method}" if success else "delivery failed"
                    print(f"[insert] {status} ({len(text)} chars)", file=sys.stderr)
            else:
                delivered, ok = "review", True
                print(f"[review] awaiting review ({len(text)} chars)", file=sys.stderr)
        except Exception as error:
            print(f"Output delivery failed ({error})", file=sys.stderr)
        finally:
            self.Delivered(delivered if ok else "failed", ok)
            if ok:
                self._keep_original(text, delivered)
            self._controller.finish()

    def _run_command(self, command_text: str) -> Optional[str]:
        """Matches `command_text` against Flow's own registered skills
        (flow/commands.py) and executes on a hit. Returns a short
        status string to deliver in place of the raw transcript, or
        None if nothing matched - the caller then delivers the
        original, unmodified text instead."""
        name = match_skill(command_text, self._skills)
        if name is None:
            return None

        if self._permissions.requires_confirmation(name) and not self._permissions.confirm(name):
            return f"Command cancelled: {name}"

        try:
            self._skills.execute(name)
            return f"Command executed: {name}"
        except Exception as error:
            return f"Command failed ({error}): {name}"

    def _confirm_command(self, description: str) -> bool:
        # shortcut: no interactive confirmation surface exists yet
        # (flow/ui/ has no modal for this) - fail closed rather than
        # silently running something that needed a yes. Replace once
        # flow/ui/ gets a real confirmation dialog wired to this.
        print(f"[command] confirmation required, no UI surface yet - denying: {description}", file=sys.stderr)
        return False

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
    """Entry point: pinky-flow-service command."""
    from flow.insert.focus import start_tracking

    service = FlowService(enable_hotkey=True)
    start_tracking()  # password-field guard for insert mode (best effort)
    service.run()


if __name__ == "__main__":
    main()
