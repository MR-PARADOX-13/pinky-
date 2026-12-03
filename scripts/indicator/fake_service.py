"""Stand-in io.github.pinky.Flow for indicator previews and the headless
shell tests: emits the real service's signals on command, so the extension
can be screenshotted in a throwaway gnome-shell without a microphone or
model. Never used by the app.

Scripted (steps run every second-ish):
    python3 scripts/indicator/fake_service.py "recording:2,level:0.8,processing:1.5,delivered:inserted"

Interactive (one command per stdin line; prints "ok" after each):
    python3 scripts/indicator/fake_service.py -
    state recording | level 0.8 | delivered clipboard | delivered failed
    | error No microphone | mode review | transcript hello
"""

import sys

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

IFACE = "io.github.pinky.Flow"


class Fake(dbus.service.Object):
    state = "idle"
    mode = "insert"

    @dbus.service.signal(IFACE, signature="ss")
    def StateChanged(self, old, new): pass

    @dbus.service.signal(IFACE, signature="d")
    def Level(self, level): pass

    @dbus.service.signal(IFACE, signature="sb")
    def Delivered(self, method, ok): pass

    @dbus.service.signal(IFACE, signature="s")
    def Error(self, message): pass

    @dbus.service.signal(IFACE, signature="s")
    def TranscriptReady(self, text): pass

    @dbus.service.signal(IFACE, signature="s")
    def ModeChanged(self, mode): pass

    @dbus.service.method(dbus.PROPERTIES_IFACE, in_signature="ss", out_signature="v")
    def Get(self, iface, prop):
        return {"State": self.state, "Mode": self.mode}[prop]

    @dbus.service.method(dbus.PROPERTIES_IFACE, in_signature="s", out_signature="a{sv}")
    def GetAll(self, iface):
        return {"State": self.state, "Mode": self.mode}

    def go(self, new):
        self.StateChanged(self.state, new)
        self.state = new

    def run(self, kind, arg):
        if kind == "state":
            self.go(arg)
        elif kind == "level":
            self.level = float(arg)
        elif kind == "delivered":
            self.Delivered(arg, arg != "failed")
            self.go("idle")
        elif kind == "error":
            self.Error(arg)
        elif kind == "mode":
            self.mode = arg
            self.ModeChanged(arg)
        elif kind == "transcript":
            self.TranscriptReady(arg)


def main():
    DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()
    name = dbus.service.BusName(IFACE, bus)  # noqa: F841 (keep the name)
    svc = Fake(bus, "/io/github/pinky/Flow")
    svc.level = 0.0
    loop = GLib.MainLoop()

    def tick():
        if svc.state == "recording":
            svc.Level(svc.level)
        return True

    GLib.timeout_add(66, tick)  # same rate as the real service

    if sys.argv[1] == "-":
        print("ready", flush=True)

        def on_line(channel, _cond):
            line = channel.readline()
            if not line:
                loop.quit()
                return False
            kind, _, arg = line.strip().partition(" ")
            svc.run(kind, arg)
            print("ok", flush=True)
            return True

        GLib.io_add_watch(GLib.IOChannel.unix_new(sys.stdin.fileno()), GLib.IO_IN | GLib.IO_HUP, on_line)
        loop.run()
        return

    t = 2000
    for step in sys.argv[1].split(","):
        kind, _, arg = step.partition(":")
        if kind in ("idle", "recording", "processing", "inserting"):
            GLib.timeout_add(t, lambda k=kind: svc.go(k) and False)
            t += int(float(arg or 1) * 1000)
        elif kind in ("level", "delivered", "error", "mode", "transcript"):
            GLib.timeout_add(t, lambda k=kind, a=arg: svc.run(k, a) and False)
            if kind in ("delivered", "error"):
                t += 1500
    GLib.timeout_add(t + 3000, loop.quit)
    loop.run()


if __name__ == "__main__":
    main()
