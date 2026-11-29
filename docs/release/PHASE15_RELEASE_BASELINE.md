# Phase 15 Release Baseline

## Automated checks run
- `./.venv/bin/python -m pytest -q` — 242 passed, 1 warning (2026-11-29)

## Manual/perf measurements required on target hardware
- Idle CPU/RAM of `pinky-flow-service` (5 min idle, no recording)
- Cold start latency to D-Bus ready
- Model load latency by backend/model
- Dictation end-to-end latency (stop -> transcript delivered)
- Memory peak during transcription

## Suggested commands
```bash
/usr/bin/time -v .venv/bin/pinky-flow-service --help || true
systemd-cgtop --cpu --memory
ps -o pid,rss,pcpu,comm -p $(pgrep -f pinky-flow-service)
python -m benchmarks.stt_benchmark --dataset <librispeech-test-clean> --limit 200 --models base.en small.en
```

## Release blockers before store submission
- Validate Phase 6 insertion matrix on real desktops/apps.
- Validate snap strict confinement interfaces and auto-connect needs.
- Confirm privacy policy text and store listing assets.
