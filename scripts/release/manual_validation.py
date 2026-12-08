#!/usr/bin/env python3
"""Interactive manual validation for Pinky Flow 1.0: the checks that need a
person, a microphone, the real GNOME session or real apps.

    .venv/bin/python scripts/release/manual_validation.py              # everything
    .venv/bin/python scripts/release/manual_validation.py --only hotkey,insert
    .venv/bin/python scripts/release/manual_validation.py --list

For each step it shows what to do (and offers to run the helper command), then
records your verdict: p = pass, f = fail, s = skip/not applicable, q = save and
quit. Only your answers are recorded; nothing is marked passed on its own.
Results go to docs/release/validation/manual-<UTC timestamp>.md. Dictated text
is never recorded; keep notes free of anything private.
"""

import argparse
import datetime
import os
import platform
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VENV = ROOT / ".venv" / "bin"
OUT_DIR = ROOT / "docs" / "release" / "validation"

APPS = [
    "Firefox (text field and URL bar)", "Google Chrome / Chromium", "VS Code", "GNOME Terminal / Ptyxis",
    "GNOME Text Editor", "LibreOffice Writer", "Telegram Desktop", "Claude Code in a terminal",
]

# (section, id, instruction, optional helper command)
STEPS = [
    ("session", "session-type", "Confirm you are in the real GNOME session you want to validate (not nested, not SSH).",
     "echo $XDG_SESSION_TYPE $XDG_CURRENT_DESKTOP; gnome-shell --version"),
    ("session", "service-up", "The service is running and owns io.github.pinky.Flow.",
     "systemctl --user --no-pager status pinky-flow | head -5; .venv/bin/pinky-flow state"),

    ("firstrun", "firstrun-open", "Reset first run and open the window. It recommends a model for this hardware "
     "and Finish stays disabled until a model is usable.",
     "rm -f ~/.config/pinky/first-run-done; .venv/bin/pinky-flow-ui"),
    ("firstrun", "firstrun-download", "In the first-run window, download a model: progress moves, completion is "
     "announced, and the row becomes usable. (Optional: cut the network mid-download, retry, confirm it completes.)", None),
    ("firstrun", "firstrun-import", "Import a local faster-whisper model folder with the folder picker.", None),
    ("firstrun", "firstrun-mic", "Click Test in the microphone row: silence and speech are reported differently.", None),
    ("firstrun", "firstrun-shortcut", "Set up the shortcut from the window; a conflict is reported for a key GNOME uses.", None),
    ("firstrun", "firstrun-finish", "Finish, then dictate once successfully without using a terminal.", None),

    ("mic", "mic-endpointing", "Endpointing with your voice: natural pauses must not cut you off.",
     ".venv/bin/python tests/manual/test_endpointing.py"),
    ("mic", "mic-unplug", "Unplug a USB or Bluetooth microphone mid-recording: the error is shown, nothing hangs.",
     ".venv/bin/python tests/manual/test_capture.py"),
    ("mic", "mic-default-change", "Change the default input in GNOME Settings → Sound, dictate: the new mic is used.", None),

    ("hotkey", "hotkey-gsettings", "Super+Alt+D (or your key) starts and stops dictation from any app.",
     ".venv/bin/pinky-flow setup-hotkey"),
    ("hotkey", "hotkey-conflict", "setup-hotkey refuses a key GNOME already uses, e.g. <Super>l.",
     ".venv/bin/pinky-flow setup-hotkey '<Super>l'"),
    ("hotkey", "hotkey-rapid", "Press the shortcut rapidly 5+ times: the final state is correct (idle or recording).", None),
    ("hotkey", "hotkey-portal", "Portal test: the GlobalShortcuts dialog offers Super+Alt+D (not Ctrl+D) and pressing it "
     "prints Activated. Record which trigger was offered in the note.",
     ".venv/bin/python tests/manual/test_portal_hotkey.py"),

    ("indicator", "ind-idle", "After a log out/in with the extension enabled: no box while idle, after the overview, "
     "or with the service stopped.", "gnome-extensions info pinky-flow-indicator@pinky.local"),
    ("indicator", "ind-states", "Listening waves follow your voice; 'Typed into the app' only when typed, "
     "'Copied' on clipboard fallback; the review bubble's Copy works.", None),
    ("indicator", "ind-themes", "Light and dark style; a fullscreen video; a display at 200% scale.", None),
    ("indicator", "ind-crash", "Kill the service mid-dictation: 'Pinky Flow stopped' shows, then disappears; the "
     "service comes back.", "systemctl --user kill -s KILL pinky-flow"),
    ("indicator", "ind-toggle", "Disable and enable the extension: nothing is left on screen.",
     "gnome-extensions disable pinky-flow-indicator@pinky.local; gnome-extensions enable pinky-flow-indicator@pinky.local"),

    ("insert", "insert-permission", "Approve the 'Allow input' dialog once; the test line is pasted correctly "
     "(Unicode, URL, quotes, second line).", ".venv/bin/pinky-flow setup-insert && .venv/bin/pinky-flow setup-insert --test"),
    *[("insert", f"insert-app-{i}", f"Insert mode into {app}: text arrives once, clipboard restored afterwards.", None)
      for i, app in enumerate(APPS, 1)],
    ("insert", "insert-password", "Focus a password field (GNOME Settings › Online Accounts, a Firefox login): "
     "dictation is NOT typed into it.", None),
    ("insert", "insert-chromium-password", "Same in a Chromium/Electron login field with accessibility on and off "
     "(record which).", None),

    ("formatting", "fmt-prefs", "Preferences → Formatting: mode and switches save, preview updates, Restore defaults "
     "works, keyboard-only navigation works, Orca reads the preview fields.", ".venv/bin/pinky-flow-ui"),
    ("formatting", "fmt-smart-voice", "Smart mode by voice: 'meet at 2 actually 3', 'first, eggs, second, bread', "
     "'Monday. Scratch that. Tuesday.' come out corrected.", None),
    ("formatting", "fmt-live-setting", "Change a setting while the service runs: the next dictation uses it.", None),
    ("formatting", "paste-original", "pinky-flow paste-original copies the raw transcript. With paste_original_in_place "
     "on, try GNOME Text Editor, Firefox and a Chromium app; record replaced/clipboard/partial per app.",
     ".venv/bin/pinky-flow paste-original"),

    ("privacy", "priv-network", "No network connections during and after several dictations (model already downloaded).",
     "ss -tunp 2>/dev/null | grep -i pinky || echo 'no sockets owned by pinky processes'"),
    ("privacy", "priv-journal", "After several dictations the journal holds no dictated words (only '(N chars)' lines).",
     "journalctl --user -u pinky-flow --since -1h --no-pager -o cat | tail -30"),

    ("snap", "snap-install", "Snap built and installed (docs/release/SNAP_BUILD.md). PortAudio loads inside the snap "
     "on a host WITHOUT libportaudio2 installed.",
     "snap run --shell pinky-ai.pinky-flow -c 'python3 -c \"import sounddevice; print(sounddevice.get_portaudio_version())\"'"),
    ("snap", "snap-service", "The snapped user service starts at login and owns the D-Bus name.",
     "systemctl --user status snap.pinky-ai.pinky-flow-service --no-pager | head -5"),
    ("snap", "snap-e2e", "Inside the snap: model download, clipboard dictation, setup-hotkey, setup-insert all work; "
     "files only under ~/snap/pinky-ai/.", None),
    ("snap", "snap-import", "Inside the snap: importing a model folder from ~/ works through the folder picker.", None),
    ("snap", "snap-remove", "sudo snap remove pinky-ai leaves nothing running.", None),
]


def environment() -> dict:
    def out(cmd):
        try:
            return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10).stdout.strip() or "?"
        except Exception:
            return "?"
    return {
        "date (UTC)": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"),
        "commit": out("git -C %s rev-parse --short HEAD" % shlex.quote(str(ROOT))) +
                  (" (dirty)" if out(f"git -C {shlex.quote(str(ROOT))} status --porcelain --untracked-files=no") != "?" else ""),
        "os": out(". /etc/os-release && echo $PRETTY_NAME"),
        "kernel": platform.release(),
        "arch": platform.machine(),
        "session": f"{os.environ.get('XDG_CURRENT_DESKTOP', '?')} / {os.environ.get('XDG_SESSION_TYPE', '?')}",
        "gnome-shell": out("gnome-shell --version"),
    }


def ask(prompt: str, allowed: str) -> str:
    while True:
        answer = input(prompt).strip().lower()[:1]
        if answer in allowed:
            return answer


def write(results, env, path: Path, total: int) -> None:
    lines = ["# Pinky Flow manual validation", "",
             "Recorded with `scripts/release/manual_validation.py`; every verdict below was entered by the tester.", "",
             "| | |", "|---|---|", *[f"| {k} | {v} |" for k, v in env.items()], "",
             "| Section | Check | Result | Note |", "|---|---|---|---|"]
    label = {"p": "✅ pass", "f": "❌ fail", "s": "⏭ skipped"}
    for section, step_id, verdict, note in results:
        lines.append(f"| {section} | {step_id} | {label[verdict]} | {note.replace('|', '/')} |")
    counts = {v: sum(r[2] == v for r in results) for v in "pfs"}
    lines += ["", f"Totals: {counts['p']} pass, {counts['f']} fail, {counts['s']} skipped, "
              f"{total - len(results)} not reached."]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", help="comma-separated sections: " + ",".join(dict.fromkeys(s[0] for s in STEPS)))
    parser.add_argument("--list", action="store_true", help="list the steps and exit")
    args = parser.parse_args()

    steps = [s for s in STEPS if not args.only or s[0] in args.only.split(",")]
    if args.list:
        for section, step_id, text, _ in steps:
            print(f"{section:<11} {step_id:<24} {text}")
        return 0
    if not sys.stdin.isatty():
        print("Run this in a terminal: it needs your answers.", file=sys.stderr)
        return 2

    env = environment()
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = OUT_DIR / f"manual-{stamp}.md"
    results = []
    print(f"{len(steps)} checks. Results: {path.relative_to(ROOT)}\n")
    try:
        for n, (section, step_id, text, command) in enumerate(steps, 1):
            print(f"\n[{n}/{len(steps)}] {section} › {step_id}\n  {text}")
            if command:
                print(f"  helper: {command}")
                if ask("  Run the helper now? [y/n] ", "yn") == "y":
                    subprocess.run(command, shell=True, cwd=ROOT)
            verdict = ask("  Result? [p]ass [f]ail [s]kip [q]uit: ", "pfsq")
            if verdict == "q":
                break
            note = input("  Note (optional, no private text): ").strip()
            if verdict == "f" and not note:
                note = input("  What went wrong? ").strip()
            results.append((section, step_id, verdict, note))
            write(results, env, path, len(steps))  # saved after every answer
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
    write(results, env, path, len(steps))
    print(f"\nSaved {len(results)} results to {path}")
    return 1 if any(r[2] == "f" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
