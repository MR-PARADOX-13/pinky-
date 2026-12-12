# Configuration

Pinky Flow is configured from **Preferences** (Formatting and Privacy pages).
Everything there is stored in `~/.config/pinky/settings.json`. You can also
edit the file by hand; the service picks up changes on the next dictation, no
restart needed.

## settings.json

```json
{
  "version": 1,
  "text_mode": "light",
  "remove_fillers": false,
  "spoken_punctuation": false,
  "self_corrections": true,
  "false_starts": true,
  "lists": true,
  "protect_terms": true,
  "keep_original": true,
  "original_seconds": 120,
  "paste_original_in_place": false
}
```

| Key | Default | Meaning |
|---|---|---|
| `text_mode` | `light` | `raw`: exactly what was heard. `light`: spacing, first capital, end full stop, repeated words, your replacements and vocabulary. `smart`: light plus the features below. |
| `remove_fillers` | `false` | Drop "um", "uh", "erm". Always on in smart mode. |
| `spoken_punctuation` | `false` | "comma", "period", "full stop", "question mark", "exclamation mark", "new line". Smart mode adds "new paragraph", "colon", "exclamation point", and keeps the word when used as a word ("the comma", "a long period of time", "comma-separated"). |
| `self_corrections` | `true` | Smart only. Explicit corrections between two values of one kind: numbers and times ("at 2 actually 3"), weekdays, dates, months, names after "I mean"/"or rather", and "… Scratch that." standing alone between punctuation. |
| `false_starts` | `true` | Smart only. A 2–6-word phrase said twice in a row is said once. Phrases with numbers or negations are kept. |
| `lists` | `true` | Smart only. "first, … second, …" (the comma after the ordinal is required), "number one … number two …", "bullet point … bullet point …" become a list. |
| `protect_terms` | `true` | Words in `vocabulary.txt` are never removed or changed by cleanup (fillers, punctuation, corrections, false starts). |
| `keep_original` | `true` | Keep the last dictation's original transcript in memory for "Paste original". |
| `original_seconds` | `120` | Forget it after this many seconds (10–600). Also forgotten when a new dictation starts. |
| `paste_original_in_place` | `false` | Experimental: replace typed text in the same field instead of copying the original. See below. |
| `language` | `"en"` | Language you dictate in: `en`, `auto` (detect; unreliable on short clips) or a code from `flow/languages.py` (`hi`, `te`, ...). Transcribes, never translates. Anything but English needs a multilingual model (`base`, `small`, `large-v3-turbo`) and is untested. Preferences → General. |
| `input_device` | `""` | Microphone, by PipeWire node name (`""` = system default). If it isn't connected, Pinky Flow re-scans, then uses the default and says so. Preferences → General. `PINKY_INPUT_DEVICE` is used when this is empty. |

**Invalid values** fall back to their default, one key at a time; the service
log names the problem. **An unreadable file** (not JSON) is renamed to
`settings.json.invalid` and the defaults are used, so dictation never stops
and your file is not lost. Writes are atomic and the file is private (0600).

**Languages.** English word rules (fillers, spoken punctuation, corrections,
false starts, lists) run only when `WHISPER_LANGUAGE` in `config.py` is
English, and are skipped for text that is mostly in a non-Latin script.

## Paste original

`pinky-flow paste-original`, the Privacy page button, or D-Bus `PasteOriginal`:

- By default the original transcript is **copied to the clipboard**.
- With `paste_original_in_place`, if the text was typed into an app, Pinky
  replaces it in place only when the same field still has focus, is not a
  password field, and the typed text occurs exactly once in the field, right
  before the cursor. Each step is re-checked and Pinky undoes its own insert
  if the field changed. AT-SPI has no transactions, so typing during those
  milliseconds can still interleave; then the result is reported as
  "partial" and the original is copied too. Not verified yet in real GTK 4,
  Chromium or Electron apps.

## Other files

Edits to these files apply on the next dictation; no restart needed.

| File | What |
|---|---|
| `~/.config/pinky/vocabulary.txt` | Names and terms to recognise (and protect). |
| `~/.config/pinky/snippets.txt` | `trigger => text` (`\n` = line break). Fires only when the whole dictation is the trigger; the text is delivered exactly as stored. Not in `raw` mode. |
| `~/.config/pinky/replacements.txt` | `wrong -> right` fixes applied to every transcript. |
| `~/.config/pinky/flow-mode.txt` | Output mode: clipboard, insert or review. |
| `~/.config/pinky/indicator.json` | Recording indicator; see [INSTALL.md](INSTALL.md). |
| `config.py` | Developer defaults (model, language, timings). |
