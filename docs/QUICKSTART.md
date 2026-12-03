# Quick start (five minutes)

This assumes Pinky Flow is installed ([INSTALL.md](INSTALL.md)) and the service is running. If you installed the snap, use `pinky-ai.pinky-flow` instead of `pinky-flow`.

You can also do steps 1 to 4 in the first-run setup window that opens with the Pinky Flow app.

## 1. Check the service (10 seconds)

    pinky-flow state

You should see something like `idle (mode: clipboard)`. If you see "Could not connect", see [TROUBLESHOOTING.md](TROUBLESHOOTING.md#the-shortcut-does-nothing).

## 2. Get a speech model (1 to 3 minutes)

See what is available:

    pinky-flow models list

| Model | Size | Language | Pick it when |
|---|---|---|---|
| tiny.en | ~75 MB | English | slow or old computer |
| base.en | ~145 MB | English | good default |
| distil-small.en | ~332 MB | English | more accuracy, still quick |
| small.en | ~484 MB | English | more accuracy, needs more CPU |
| large-v3-turbo | ~1.6 GB | many languages | other languages; needs a fast computer |

Only base.en has been benchmarked so far ([BENCHMARKS.md](BENCHMARKS.md)).

Download and select one:

    pinky-flow models download base.en
    pinky-flow models use base.en

This is the only step that uses the internet. After it, dictation works offline.

## 3. Set a shortcut (30 seconds)

    pinky-flow setup-hotkey

This binds **Super+Alt+D** to start and stop dictation. To use a different key:

    pinky-flow setup-hotkey '<Super><Alt>s'

If the key is already used by GNOME or another shortcut, Flow tells you and does nothing. Pick another key.

## 4. Dictate (30 seconds)

1. Click into any text field.
2. Press Super+Alt+D. The recording indicator appears.
3. Speak.
4. Press Super+Alt+D again.
5. Press Ctrl+V to paste.

Recording stops by itself after 120 seconds.

## 5. Optional: type automatically

By default the text goes to the clipboard and you paste it. To have Flow paste it for you:

    pinky-flow setup-insert

Approve the desktop's "Remote desktop" / "Allow input" dialog. Flow only asks for keyboard input, and the desktop remembers your choice. Then:

    pinky-flow mode insert

Test it with `pinky-flow setup-insert --test` (focus a text field within 5 seconds). If automatic typing fails, the text stays on the clipboard and a notification says why.

## Output modes

    pinky-flow mode clipboard   # default: copied, you press Ctrl+V
    pinky-flow mode insert      # pasted into the focused app
    pinky-flow mode review      # shown in the window/indicator; copy it yourself

You can also switch by voice. Say "pinky command switch to review mode" or "pinky command switch to clipboard mode". These are the only two voice commands. Anything else after "pinky command" is typed as normal text. Flow never runs programs from speech.

## Better recognition of names

Add names and terms, one per line, to `~/.config/pinky/vocabulary.txt`. Fix words that are often misheard with `wrong => right` lines in `~/.config/pinky/replacements.txt`.

## Something wrong?

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
