# Licence review for MIT

Checked 2026-12-03 for the proposed MIT licence of Pinky Flow. This is an
engineering review, not legal advice.

## Python dependencies of Pinky Flow (installed versions, from package metadata)

| Package | Licence |
|---|---|
| numpy 2.5.2 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| sounddevice 0.5.6, cffi | MIT, MIT-0 |
| faster-whisper 1.2.1, ctranslate2 4.9.1, onnxruntime 1.32.0 | MIT |
| requests, huggingface-hub, tokenizers, hf-xet, flatbuffers | Apache-2.0 |
| av 19.0.2, idna, click, fsspec, pycparser, protobuf, httpx2, httpcore2 | BSD-3-Clause |
| urllib3, charset_normalizer, filelock, pyyaml, anyio, h11, truststore | MIT |
| tqdm | MPL-2.0 AND MIT |
| certifi | MPL-2.0 |
| packaging; typing-extensions | Apache-2.0 OR BSD-2-Clause; PSF-2.0 |

All are compatible with an MIT project. MPL-2.0 (certifi, tqdm) is
file-level copyleft: fine to bundle unmodified; keep their licence texts.

## System libraries (used, not bundled except in the snap)

PyGObject 3.56 (LGPL-2.1+), GTK 4 / libadwaita (LGPL-2.1+), dbus-python
(Expat/MIT), GNOME Shell APIs (the extension runs inside GPL-2+ GNOME Shell;
extensions are conventionally GPL-2.0-or-later compatible — MIT code is
compatible with that). Dynamic linking to LGPL libraries is fine; a snap that
ships them must include their licence notices.

## Models (downloaded by the user, not in the repository)

Whisper weights: MIT (OpenAI). faster-whisper conversions (Systran): MIT.
OpenVINO int8 conversions: Apache-2.0.

## Open item — needs the owner

`assets/animation/reference/voice-button-states.gif` and `iconref.png`, and
the `pinky-classic` layers cut from them, have no recorded source or licence.
Before MIT applies to them, confirm you created them or have the right to
redistribute them under MIT (or list them under a separate licence).

### Provenance findings, 2026-12-07 (needs the owner)

These are observations from the files themselves, not conclusions:

| File | Shipped? | Observation |
|---|---|---|
| `assets/animation/animationref.mp4` (1280×720, 10 s, 24 fps) | **Yes**: main window video, snap `assets` part | A four-point sparkle mark sits in the bottom-right corner of every frame. That mark is consistent with the visible watermark that AI image/video generators (for example Google's Gemini/Veo) add. No metadata names a tool or author (only generic MP4 brand tags) |
| `assets/animation/reference/iconref.png` (2752×1536) | No, but it is the source of the app icons | The same sparkle mark in the bottom-right corner, no metadata |
| `assets/icons/icon-*.png`, `pinky-flow.png`, `hicolor/*/io.github.pinky.FlowUI.png` | **Yes**: desktop file, snap `icon:`, store listing | Cut from `iconref.png`. The 256 px icon still has the sparkle mark (lower right) and about 13,800 semi-transparent paper-texture pixels, visible as a grey smear on dark backgrounds |
| `assets/animation/pinky-flow-indicator.gif` / `.webp` (untracked) | No: no code, test or packaging refers to them | 180×101, 120 frames at 80 ms (9.6 s loop), same content as `animationref.mp4` downscaled, including the sparkle mark. 2.1 MB + 3.2 MB |
| `assets/animation/reference/voice-button-states.gif` → `pinky-classic/*.png` (indicator layers) | **Yes**: GNOME Shell extension | No mark found in the corner of frame 0; origin still unrecorded |

If the artwork was generated with an AI tool, the owner needs to check that tool's terms for redistribution, decide whether to keep a visible mark in shipped art, and know that copyright in purely AI-generated images is unsettled in several jurisdictions, so MIT may not meaningfully apply to them. This is an engineering note, not legal advice. Options, all needing the owner: confirm the source and record it here; regenerate or redraw the shipped icon and video without the mark; or drop the video from the main window and the snap.

## Not in scope

The Pinky chat assistant extras (openvino, ollama, opencv, ...) are optional
and not part of Pinky Flow's install.
