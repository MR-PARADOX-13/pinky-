# Development state (overnight mission 2026-12-08 → 09)

Branch `pinky-flow`. Resume here after an interruption: read this file, then TASK_CHECKLIST.md.

## Baseline (verified 2026-12-08 22:40)
- 511 tests passed at `2b3391f` + uncommitted release fixes; committed as `7112ae1`.
- P0 blockers that need the owner/root/a person: licence (B1), artwork provenance (B2), snap build (B3/B4), manual validation (B5). See `docs/release/RELEASE_READINESS.md`.

## Done this session (each commit verified by the full suite)
| Commit | What | Evidence |
|---|---|---|
| 7112ae1 | Previous pass's release fixes #15–#20 | 511 passed |
| ec6a849 | Transcription off the D-Bus main loop; Cancel works while transcribing; model preload while speaking; failed STT backend remembered | cold load 10.1 s → 0.39 s; first dictation 10.5 s → 5.0 s (measured) |
| 61a80d1 | Microphone + language in Preferences; multilingual base/small; mic rescan + default fallback | 530 tests; real mic recorded by node name; fallback 0.14 s |

## In flight
- large-v3-turbo download (for a Hindi/Telugu check) — retried after a CDN error.

## Known test flake
- `tests/test_indicator_shell.py` (headless GNOME Shell) times out under CPU/network load; passes alone (12/12).
