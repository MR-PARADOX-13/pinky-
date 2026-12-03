# Licensing review

## RELEASE BLOCKER: no LICENSE file

The repository has **no LICENSE file**. Without one, nobody else may legally use, copy or redistribute the code, and the Snap Store listing needs a licence (the `license:` field in `snap/snapcraft.yaml` is commented out for this reason).

TODO (owner):

1. Choose a licence. Check it is compatible with the bundled components below (notably LGPL and GPL system tools in the snap).
2. Add `LICENSE` at the repository root.
3. Set `license: <SPDX id>` in `snap/snapcraft.yaml` and add `license` to `pyproject.toml`.
4. Update the README "License" section.

## How this list was made

- Python packages: read from the installed package metadata in the project's `.venv` (`License-Expression`, `License`, or licence classifiers) on 2026-12-03. Versions are those installed, which match the pins in `pyproject.toml`.
- System packages: read from `/usr/share/doc/<package>/copyright` on the development machine (Ubuntu 26.04).
- "check" means the licence could not be read reliably from metadata. Confirm by hand.
- This is not legal advice.

## Python dependencies shipped with Pinky Flow

Direct (`pyproject.toml` `dependencies` and the `[dbus]` extra):

| Package | Version | Licence (from metadata) |
|---|---|---|
| numpy | 2.5.2 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| sounddevice | 0.5.6 | MIT |
| faster-whisper | 1.2.1 | MIT |
| requests | 2.34.2 | Apache-2.0 |
| dbus-python | 1.5.1 | MIT AND (GPL-2.0-or-later OR AFL-2.1) |
| PyGObject | 3.58.1 | LGPL-2.0-or-later (classifier: "LGPLv2+") |
| pycairo (pulled in by PyGObject) | 1.29.2 | LGPL-2.1-only OR MPL-1.1 |

Transitive, through faster-whisper and requests:

| Package | Version | Licence (from metadata) |
|---|---|---|
| ctranslate2 | 4.9.1 | MIT |
| tokenizers | 0.23.3 | Apache-2.0 (classifier only) |
| huggingface_hub | 2.5.0 | Apache-2.0 |
| av (PyAV) | 19.0.2 | BSD-3-Clause. **check**: PyAV wheels bundle FFmpeg libraries, which are LGPL or GPL depending on the build. Confirm which FFmpeg build the wheel ships. |
| onnxruntime | 1.32.0 | MIT |
| tqdm | 4.70.1 | MPL-2.0 AND MIT |
| urllib3 | 2.8.0 | MIT |
| certifi | 2026.11.20 | MPL-2.0 |
| idna | 3.20 | BSD-3-Clause |
| charset-normalizer | 3.5.3 | MIT |

TODO (owner): this transitive list is not exhaustive. Before release, generate the full list from the built snap (for example with `pip-licenses` inside the build environment) and check bundled native libraries inside wheels (ctranslate2, onnxruntime, av, tokenizers).

Optional extra `[openvino-stt]` (not shipped in the snap):

| Package | Version | Licence |
|---|---|---|
| openvino | 2026.4.1 | Apache-2.0 |
| openvino-genai | 2026.4.1.0 | Apache-2.0 (classifier) |

## System libraries and tools staged into the snap

| Package | Purpose | Licence (from Debian copyright file) |
|---|---|---|
| libportaudio2 (PortAudio) | audio capture for sounddevice | MIT-style (PortAudio licence) |
| libdbus-1-3 | D-Bus | GPL-2+ or AFL-2.1 (plus Expat and BSD parts) |
| wl-clipboard | clipboard on Wayland | GPL-3.0+ |
| xclip | clipboard on X11 | GPL-2.0+ |
| libnotify-bin | notifications | LGPL-2.1-or-later (check) |
| gir1.2-atspi-2.0 | password-field detection | LGPL-2+ / LGPL-2.1 |

GTK 4, libadwaita and the GNOME runtime come from the snap's `gnome` extension (the GNOME platform snap), not from this package.

`wl-clipboard` and `xclip` are separate programs that Flow runs as commands, not libraries it links to. TODO (owner): confirm this is fine for the licence you choose.

## Speech models

Models are not bundled. The user downloads them from Hugging Face through `pinky-flow models download`.

| Model | Source | Licence |
|---|---|---|
| tiny.en, base.en, small.en, large-v3-turbo | CTranslate2 conversions of OpenAI Whisper, published by Systran on Hugging Face (used by faster-whisper) | OpenAI's Whisper weights are MIT. **check** each Systran repo's model card. |
| distil-small.en | Distil-Whisper | MIT. **check** the repo's model card. |

TODO (owner): open each model's Hugging Face page and confirm the licence on its card. `flow/models/manager.py` records "MIT" for all five; update it if any card says otherwise. Also confirm which repo `large-v3-turbo` resolves to, since it may not be a Systran repo.

The optional OpenVINO engine uses `OpenVINO/whisper-*-int8-ov` models (Apache-2.0, per [BENCHMARKS.md](BENCHMARKS.md)).

## Assets

TODO (owner): confirm you have the rights to the icons in `assets/icons/` and the animation in `assets/animation/`, both shipped in the snap.

## Benchmark data

The LibriSpeech test-clean dataset used for benchmarks (CC BY 4.0) is not shipped.
