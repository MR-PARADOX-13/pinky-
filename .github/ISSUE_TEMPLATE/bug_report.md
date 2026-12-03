---
name: Bug report
about: Something in Pinky Flow doesn't work as expected
title: "[bug] "
labels: bug
---

<!--
PLEASE DO NOT PASTE WHAT YOU DICTATED.
Describe the problem in general words ("the last word was missing",
"a sentence was pasted twice"). Do not paste transcripts, and do not paste
output from `pinky-flow watch`, which prints your dictated text.
-->

## What happened

## What you expected

## Steps to reproduce

1.
2.
3.

## Your setup

- Install method: <!-- snap / from source -->
- Pinky Flow version or commit: <!-- `snap info pinky-ai` or `git rev-parse --short HEAD` -->
- Ubuntu version: <!-- `lsb_release -d` -->
- GNOME version: <!-- `gnome-shell --version` -->
- Session type: <!-- `echo $XDG_SESSION_TYPE` (wayland / x11) -->
- Output mode: <!-- `pinky-flow mode` (clipboard / insert / review) -->
- App you were dictating into (if relevant):

## Diagnose output

Run this and paste the output. It contains no personal data (no usernames, paths or serial numbers).

```bash
pinky-flow diagnose --json
```

```json
(paste here)
```

## Service log (optional)

```bash
journalctl --user -u pinky-flow --since "15 min ago" --no-pager
# snap: journalctl --user -u snap.pinky-ai.pinky-flow-service --since "15 min ago" --no-pager
```

The log does not contain dictated text, but read it before pasting.

```
(paste here)
```
