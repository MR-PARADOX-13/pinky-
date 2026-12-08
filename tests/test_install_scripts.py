"""Install scripts -> uninstall.sh round trip, in a sandbox.

HOME is a temp dir, gsettings writes to a private dconf on a private D-Bus,
and `systemctl` / `gnome-extensions` are logging stand-ins, so the real
user's service, extensions and shortcuts are never touched.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SLOT = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/pinky-flow-toggle/"
OTHER = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom0/"
MEDIA = "org.gnome.settings-daemon.plugins.media-keys"

pytestmark = pytest.mark.skipif(
    not (shutil.which("dbus-daemon") and shutil.which("gsettings")
         and subprocess.run(["gsettings", "list-schemas"], capture_output=True, text=True).stdout.count(MEDIA)),
    reason="needs dbus-daemon, gsettings and the GNOME media-keys schema")


@pytest.fixture
def sandbox(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "calls.log"
    for tool in ("systemctl", "gnome-extensions"):
        stub = bin_dir / tool
        stub.write_text(f'#!/bin/sh\necho "{tool} $*" >> "{log}"\n')
        stub.chmod(0o755)
    run = tmp_path / "run"
    run.mkdir(mode=0o700)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("XDG_", "DBUS"))}
    env.update(HOME=str(tmp_path), XDG_RUNTIME_DIR=str(run), PATH=f"{bin_dir}:{env['PATH']}")
    bus = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--print-address=1"],
                           stdout=subprocess.PIPE, text=True, env=env)  # dconf inherits the sandbox HOME
    env["DBUS_SESSION_BUS_ADDRESS"] = bus.stdout.readline().strip()

    def sh(*args):
        return subprocess.run(args, env=env, capture_output=True, text=True, check=True).stdout

    sh.home, sh.log = tmp_path, log
    yield sh
    bus.terminate()
    bus.wait()


def files_under(home: Path):
    skip = ("bin", "run", ".config/dconf", ".cache", "calls.log", ".config/pinky",
            ".local/share/applications/mimeinfo.cache")  # shared cache, checked separately
    return sorted(str(p.relative_to(home)) for p in home.rglob("*")
                  if p.is_file() and not str(p.relative_to(home)).startswith(skip))


def test_install_then_uninstall_leaves_nothing_but_keeps_other_shortcuts(sandbox):
    sandbox("gsettings", "set", MEDIA, "custom-keybindings", f"['{OTHER}']")  # someone else's shortcut
    before = files_under(sandbox.home)

    for script in ("install-systemd-service.sh", "install-desktop-file.sh",
                   "install-shell-extension.sh", "install-hotkey-fallback.sh"):
        sandbox("bash", str(ROOT / "scripts/flow" / script))
    installed = files_under(sandbox.home)
    assert ".config/systemd/user/pinky-flow.service" in installed
    assert ".local/share/applications/io.github.pinky.FlowUI.desktop" in installed
    assert any("pinky-flow-indicator@pinky.local/indicator.js" in f for f in installed)
    assert SLOT in sandbox("gsettings", "get", MEDIA, "custom-keybindings")

    out = sandbox("bash", str(ROOT / "scripts/flow/uninstall.sh"))
    assert files_under(sandbox.home) == before
    cache = sandbox.home / ".local/share/applications/mimeinfo.cache"
    assert not cache.exists() or "pinky" not in cache.read_text()
    assert sandbox("gsettings", "get", MEDIA, "custom-keybindings").strip() == f"['{OTHER}']"
    assert sandbox("gsettings", "get", f"{MEDIA}.custom-keybinding:{SLOT}", "binding").strip() == "''"
    calls = sandbox.log.read_text()
    assert "systemctl --user disable --now pinky-flow.service" in calls
    assert "gnome-extensions disable pinky-flow-indicator@pinky.local" in calls
    assert "Kept settings" in out

    again = sandbox("bash", str(ROOT / "scripts/flow/uninstall.sh"))  # idempotent
    assert "Done." in again


def test_purge_deletes_settings_and_models_only(sandbox):
    (sandbox.home / ".config/pinky").mkdir(parents=True)
    (sandbox.home / ".config/pinky/flow-mode.txt").write_text("insert")
    (sandbox.home / ".local/share/pinky/models/tiny.en").mkdir(parents=True)
    (sandbox.home / "keep-me.txt").write_text("unrelated")

    sandbox("bash", str(ROOT / "scripts/flow/uninstall.sh"), "--purge")

    assert not (sandbox.home / ".config/pinky").exists()
    assert not (sandbox.home / ".local/share/pinky").exists()
    assert (sandbox.home / "keep-me.txt").exists()


def test_service_unit_gives_up_on_a_crash_loop():
    # Regression: a moved .venv made the unit restart every ~2 s for days.
    unit = (ROOT / "packaging" / "pinky-flow.service").read_text()
    assert "StartLimitIntervalSec=60" in unit and "StartLimitBurst=5" in unit
    assert "Restart=on-failure" in unit  # single crashes still recover (PKG-4)
