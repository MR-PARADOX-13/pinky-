# Text insertion compatibility

How dictated text reaches other apps, and where that has actually been
checked. **A cell says "works" only after a person saw it work.** Nothing
below is assumed from documentation.

## How it works

Output mode `insert` (`pinky-flow mode insert`) uses this chain
(`flow/insert/`):

1. **Portal paste.** Uses the `xdg-desktop-portal` RemoteDesktop interface,
   which is the supported route on Wayland and works under strict snap
   confinement. Pinky puts the text on the CLIPBOARD and PRIMARY selections
   and sends **Shift+Insert** through a keyboard-only portal session. It then
   puts your previous clipboard text back after 1 s.
   - It never shows a permission dialog during dictation. Instead you run
     `pinky-flow setup-insert` once, approve the dialog, and Pinky keeps the
     desktop's restore token (`~/.config/pinky/insert-portal-token`, mode 0600).
   - It skips fields that AT-SPI reports as password fields. GTK and Qt apps
     report this always; Chromium and Electron apps only when desktop
     accessibility is on.
2. **Clipboard + notification.** If step 1 is unavailable, refused or fails,
   the text is copied and a notification says why and to press Ctrl+V.

Why paste instead of typing key by key: Mutter drops keysyms that the current
keyboard layout doesn't contain, so typing would lose characters like `✓`, `é`
and `—`. Paste delivers the exact bytes.

Why Shift+Insert: Ctrl+V types a literal `^V` in terminals, and Ctrl+Shift+V
opens the Markdown preview in VS Code. Terminals using VTE paste PRIMARY on
Shift+Insert, which is why PRIMARY is set too. You can change the chord with
`INSERT_PASTE_KEYSYMS` in `config.py`.

## Known limitations (by design)

- Only plain text from the previous clipboard is restored. If an image or
  rich content was on the clipboard, it is replaced by the dictation.
- Clipboard managers will see each dictation briefly.
- On GNOME, a screen-sharing indicator appears for the fraction of a second
  each paste session is open.
- Password detection is best effort. Without accessibility information it
  can't know what kind of field has focus.

## Verified so far (automated / plumbing)

| Check | Result | Evidence |
|---|---|---|
| `wl-copy` / `wl-paste` round trip of Unicode + newlines, CLIPBOARD and PRIMARY, from a background process | ✅ | GNOME 50.1 Wayland, Ubuntu 26.04, 2026-12-03 |
| Portal `CreateSession` + `SelectDevices(keyboard, persist)` signatures accepted by the real portal | ✅ | same machine, 2026-12-03 |
| Portal `Start` (permission dialog), restore token reuse, key events | ⬜ needs a person to click the dialog | run the steps below |
| Fallback logic, token handling, password skip, clipboard restore | ✅ unit tests | `tests/test_insert.py` |

## Manual test procedure

```bash
pinky-flow setup-insert          # approve the dialog once (keyboard only)
pinky-flow setup-insert --test   # 5 s to focus a text field; pastes:
#   Pinky test: héllo ✓ — https://example.com/a_b?x=1 `code` "quotes"
#   second line
pinky-flow setup-insert --test   # run again: there must be NO dialog this time
```

For each app, record pass/fail in the table. Pass means the line appears
exactly, both lines are present, nothing appears in another window, and the
previous clipboard text comes back within a couple of seconds.

Then dictate for real (`pinky-flow mode insert`, hotkey, speak, hotkey).

## Application matrix — GNOME 50 Wayland, Ubuntu 26.04 (primary target)

| App | Toolkit | Portal paste | Clipboard fallback | Notes |
|---|---|---|---|---|
| Firefox (text field, URL bar) | Gecko | ⬜ not tested | ⬜ not tested | |
| Google Chrome / Chromium | Chromium | ⬜ not tested | ⬜ not tested | |
| VS Code (snap, classic) | Electron | ⬜ not tested | ⬜ not tested | |
| GNOME Terminal / Ptyxis | VTE | ⬜ not tested | ⬜ not tested | multiline paste may prompt or run lines |
| GNOME Text Editor | GTK4 | ⬜ not tested | ⬜ not tested | |
| LibreOffice Writer | VCL | ⬜ not tested | ⬜ not tested | |
| Telegram Desktop | Qt | ⬜ not tested | ⬜ not tested | |
| Claude Code (in a terminal) | VTE + TUI | ⬜ not tested | ⬜ not tested | |
| Password field (e.g. GNOME Settings › Online Accounts) | GTK | ⬜ must be skipped | ⬜ | |

## Other sessions

| Session | Status |
|---|---|
| GNOME X11 | ⬜ not tested. The portal also exists on X11 sessions; `xclip` is the clipboard tool |
| KDE Plasma Wayland / X11 | ⬜ not tested. `xdg-desktop-portal-kde` implements RemoteDesktop |
| XFCE X11 | ⬜ not tested. No RemoteDesktop portal is expected, so it falls back to the clipboard |
| Inside the strict snap | ⬜ not tested (snap not built yet, see `docs/RELEASE_PROGRESS.md`) |
