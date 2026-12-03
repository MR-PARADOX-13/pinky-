"""The indicator extension inside a real (headless) GNOME Shell.

Pixels, not mocks: a throwaway gnome-shell runs on a private D-Bus with its
own HOME, the extension is installed by the real install script, the fake
service (scripts/indicator/fake_service.py) drives it, and the shell's own
screenshot API captures the result. Your desktop session is never touched.

Skipped when gnome-shell can't run headless here; PINKY_SKIP_SHELL_TESTS=1
skips it too (it takes about a minute).
"""

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest

gi = pytest.importorskip("gi")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, Gio, GLib  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
UUID = "pinky-flow-indicator@pinky.local"
W, H = 1920, 1080
BAND = (H - 330, H)  # bottom band where the button + bubble live (top bar clock excluded)

# Ball centre on screen for the default config (bottom-center, size 96, margin 32),
# mirroring extension.js _position().
_w = round(460 * 96 / 222)
_s = _w / 460
_hx, _hy = round((W - 96) / 2), H - round(209 * _s) - 32
BALL = (_hx - round(128 * _s) + round(229.3 * _s), _hy - round(18 * _s) + round(105 * _s))

pytestmark = [
    pytest.mark.skipif(os.environ.get("PINKY_SKIP_SHELL_TESTS") == "1", reason="PINKY_SKIP_SHELL_TESTS=1"),
    pytest.mark.skipif(not (shutil.which("gnome-shell") and shutil.which("dbus-daemon")),
                       reason="needs gnome-shell and dbus-daemon"),
]


class Session:
    def __init__(self, tmp: Path, monitor=f"{W}x{H}"):
        self.tmp = tmp
        run = tmp / "run"
        run.mkdir(mode=0o700)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("XDG_", "WAYLAND", "DISPLAY", "DBUS"))}
        self.env.update(HOME=str(tmp), XDG_RUNTIME_DIR=str(run), WAYLAND_DISPLAY="pinky-test")
        # The bus gets the isolated env too: services it activates (dconf!) inherit it,
        # so settings land in tmp/.config, never in the real user's dconf database.
        self.bus = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--print-address=1"],
                                    stdout=subprocess.PIPE, text=True, env=self.env)
        self.address = self.bus.stdout.readline().strip()
        self.env["DBUS_SESSION_BUS_ADDRESS"] = self.address
        subprocess.run(["bash", str(ROOT / "scripts/flow/install-shell-extension.sh")], env=self.env,
                       check=True, capture_output=True)
        self.log = open(tmp / "shell.log", "w")
        self.shell = subprocess.Popen(["gnome-shell", "--headless", "--wayland", "--no-x11", "--wayland-display=pinky-test",
                                       "--virtual-monitor", monitor], env=self.env, stdout=self.log, stderr=subprocess.STDOUT)
        self.conn = Gio.DBusConnection.new_for_address_sync(
            self.address, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION)
        self.fake = None
        for _ in range(150):
            try:
                self.call("org.gnome.Shell", "/org/gnome/Shell", "org.freedesktop.DBus.Properties", "Get",
                          GLib.Variant("(ss)", ("org.gnome.Shell", "ShellVersion")))
                break
            except GLib.Error:
                time.sleep(0.2)
        else:
            self.close()
            pytest.skip("headless gnome-shell did not start")
        # The shell only takes screenshots for allowlisted names; nobody owns this
        # one on the private bus, so the test does.
        self.call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "RequestName",
                  GLib.Variant("(su)", ("org.gnome.SettingsDaemon.MediaKeys", 4)))
        time.sleep(2)  # startup animation
        self.overview(True)  # settle the scene (wallpaper loads late) before any baseline
        self.overview(False)

    def call(self, dest, path, iface, method, args=None):
        return self.conn.call_sync(dest, path, iface, method, args, None, Gio.DBusCallFlags.NONE, 10000, None)

    def extension(self, enabled: bool):
        self.call("org.gnome.Shell.Extensions", "/org/gnome/Shell/Extensions", "org.gnome.Shell.Extensions",
                  "EnableExtension" if enabled else "DisableExtension", GLib.Variant("(s)", (UUID,)))
        time.sleep(0.8)

    def overview(self, visible: bool):
        self.call("org.gnome.Shell", "/org/gnome/Shell", "org.freedesktop.DBus.Properties", "Set",
                  GLib.Variant("(ssv)", ("org.gnome.Shell", "OverviewActive", GLib.Variant("b", visible))))
        time.sleep(1.2)

    def shot(self, name: str) -> np.ndarray:
        path = str(self.tmp / f"{name}.png")
        self.call("org.gnome.Shell.Screenshot", "/org/gnome/Shell/Screenshot", "org.gnome.Shell.Screenshot",
                  "Screenshot", GLib.Variant("(bbs)", (False, False, path)))
        pb = GdkPixbuf.Pixbuf.new_from_file(path)
        a = np.frombuffer(pb.get_pixels(), np.uint8).reshape(pb.get_height(), pb.get_rowstride())
        return a[:, :pb.get_width() * pb.get_n_channels()].reshape(pb.get_height(), pb.get_width(), -1)[..., :3]

    def band(self, name):
        return self.shot(name)[BAND[0]:BAND[1]].astype(int)

    def start_fake(self):
        self.fake = subprocess.Popen([sys.executable, str(ROOT / "scripts/indicator/fake_service.py"), "-"],
                                     env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        assert self.fake.stdout.readline().strip() == "ready"
        time.sleep(0.5)

    def send(self, *commands, wait=0.6):
        for c in commands:
            self.fake.stdin.write(c + "\n")
            self.fake.stdin.flush()
            assert self.fake.stdout.readline().strip() == "ok"
        time.sleep(wait)

    def kill_fake(self, sig=signal.SIGKILL):
        self.fake.send_signal(sig)
        self.fake.wait()
        self.fake = None

    def js_errors(self):
        self.log.flush()
        text = (self.tmp / "shell.log").read_text(errors="replace")
        return [line for line in text.splitlines()
                if UUID in line or "Pinky Flow indicator" in line or "JS ERROR" in line]

    def close(self):
        for p in (self.fake, self.shell, self.bus):
            if p and p.poll() is None:
                p.terminate()
                try:
                    p.wait(5)
                except subprocess.TimeoutExpired:
                    p.kill()
        self.log.close()


def same(a, b, tol=6):
    return int((np.abs(a - b).max(-1) > tol).sum()) < 20


def ball_colour(img):
    """Median colour just below the ball's highlight, on the full screenshot."""
    x, y = BALL[0], BALL[1] + 4
    r, g, b = np.median(img[y - 2:y + 3, x - 2:x + 3].reshape(-1, 3), axis=0)
    if r > 150 and g < 110 and b < 110:
        return "red"
    if r > 180 and 90 <= g <= 190 and b < 90:
        return "orange"
    if g > 150 and r < 150 and b < 150:
        return "green"
    if b >= r and abs(r - g) < 40 and r < 170:
        return "slate"
    return f"rgb({r:.0f},{g:.0f},{b:.0f})"


@pytest.fixture(scope="module")
def shell(tmp_path_factory):
    session = Session(tmp_path_factory.mktemp("shell"))
    session.baseline = session.band("baseline")
    yield session
    session.close()


def test_enabled_without_service_draws_nothing_even_after_overview(shell):
    # Regression: addChrome(trackFullscreen) force-shows its actor on add and on every
    # overview/fullscreen change; the old code hid that very actor -> two white boxes.
    shell.extension(True)
    assert same(shell.band("enabled-no-service"), shell.baseline)
    shell.overview(True)
    shell.overview(False)
    assert same(shell.band("after-overview"), shell.baseline)


def test_listening_is_red_and_follows_mic_level(shell):
    shell.start_fake()
    assert same(shell.band("service-idle"), shell.baseline)
    shell.send("level 0.0", "state recording", wait=1.0)
    quiet = shell.shot("recording-quiet")
    assert ball_colour(quiet) == "red"
    shell.send("level 1.0", wait=0.8)
    loud = shell.shot("recording-loud")
    assert ball_colour(loud) == "red"
    # louder voice = stronger halo around the housing (left edge of the button)
    x0, y = BALL[0] - 60, BALL[1]
    assert loud[y - 10:y + 10, x0 - 10:x0].astype(int).sum() != quiet[y - 10:y + 10, x0 - 10:x0].astype(int).sum()


def test_processing_and_delivery_states(shell):
    shell.send("state processing", wait=0.5)
    assert ball_colour(shell.shot("processing")) == "orange"
    shell.send("state inserting", wait=0.5)
    delivering = shell.shot("delivering")
    assert ball_colour(delivering) == "orange", "no success before Delivered"
    shell.send("delivered inserted", wait=0.5)
    assert ball_colour(shell.shot("inserted")) == "green"
    time.sleep(3.0)  # success hold + fade
    assert same(shell.band("settled"), shell.baseline)


@pytest.mark.parametrize("method,colour", [("clipboard", "green"), ("command", "green"), ("failed", "slate")])
def test_delivery_feedback(shell, method, colour):
    shell.send("state processing", f"delivered {method}", wait=0.6)
    img = shell.shot(f"delivered-{method}")
    assert ball_colour(img) == colour
    # a bubble says what happened (white box above the button)
    assert (img[BALL[1] - 110:BALL[1] - 60, BALL[0] - 100:BALL[0] + 100].min(-1) > 235).sum() > 500
    time.sleep(4.0)
    assert same(shell.band(f"settled-{method}"), shell.baseline)


def test_review_shows_transcript_with_copy_then_settles(shell):
    shell.send("mode review", "state processing", "transcript hello from the test", "delivered review", wait=0.6)
    img = shell.shot("review")
    assert ball_colour(img) == "green"
    assert (img[BALL[1] - 120:BALL[1] - 50, BALL[0] - 100:BALL[0] + 100].min(-1) > 235).sum() > 500
    shell.send("mode insert", "state recording", wait=0.6)  # a new recording replaces it at once
    assert ball_colour(shell.shot("review-interrupted")) == "red"
    shell.send("state idle", wait=0.6)
    assert same(shell.band("review-cancelled"), shell.baseline)


def test_rapid_toggles_leave_nothing_behind(shell):
    for i in range(40):
        shell.send("state recording" if i % 2 == 0 else "state idle", wait=0.02)
    time.sleep(0.8)
    assert same(shell.band("after-rapid-toggles"), shell.baseline)


def test_backend_crash_mid_recording_then_restart(shell):
    shell.send("state recording", wait=0.6)
    shell.kill_fake()
    time.sleep(0.6)
    assert ball_colour(shell.shot("crashed")) == "slate"
    time.sleep(4.0)  # error_ms + fade
    assert same(shell.band("after-crash"), shell.baseline)
    shell.start_fake()
    assert same(shell.band("after-restart"), shell.baseline)
    shell.send("state recording", wait=0.6)
    assert ball_colour(shell.shot("recording-after-restart")) == "red"
    shell.send("state idle", wait=0.6)


def test_disable_enable_cycles_no_duplicates_no_leaked_signals(shell):
    shell.send("error No microphone", wait=0.8)  # error is a static picture
    first = shell.band("error-first")
    assert not same(first, shell.baseline)
    shell.extension(False)
    assert same(shell.band("disabled"), shell.baseline)
    shell.send("error No microphone", "state recording", wait=0.6)  # nobody may react now
    assert same(shell.band("disabled-signals"), shell.baseline)
    shell.send("state idle", wait=0.2)
    for _ in range(5):
        shell.extension(True)
        shell.extension(False)
    shell.extension(True)
    shell.send("error No microphone", wait=0.8)
    # five old copies left behind would composite on top of each other
    assert same(shell.band("error-after-cycles"), first)
    time.sleep(4.0)
    assert same(shell.band("error-settled"), shell.baseline)


FULLSCREEN_APP = """
import gi; gi.require_version("Gtk", "4.0"); from gi.repository import Gtk
app = Gtk.Application(application_id="org.pinky.FullscreenTest")
def activate(a):
    w = Gtk.ApplicationWindow(application=a); w.set_child(Gtk.Label(label="fullscreen")); w.present(); w.fullscreen()
app.connect("activate", activate); app.run([])
"""


def test_user_config_right_edge_visible_over_fullscreen(shell):
    # A user's file verbatim: camelCase keys, bare "right", boolean reducedMotion.
    config = shell.tmp / ".config/pinky/indicator.json"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text('{"size": 48, "margin": 0, "position": "right", "glow": 0.98, "speed": 1,'
                      ' "showFullscreen": true, "reducedMotion": false}')
    app = None
    try:
        shell.extension(False)
        shell.extension(True)
        app = subprocess.Popen([sys.executable, "-c", FULLSCREEN_APP], env=shell.env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(3)
        shell.send("level 0.5", "state recording", wait=0.8)
        img = shell.shot("fullscreen-right").astype(int)
        r, g, b = img[..., 0], img[..., 1], img[..., 2]
        red = (r > 180) & (g < 90) & (b < 90)
        assert red[480:600, 1840:].sum() > 50, "ball at the middle of the right edge, over the fullscreen app"
        assert red[:, :1700].sum() == 0
        shell.send("state idle", wait=0.6)
    finally:
        if app:
            app.terminate()
            app.wait()
        config.unlink()
        shell.extension(False)
        shell.extension(True)


def test_shell_logged_no_errors(shell):
    assert shell.js_errors() == []
