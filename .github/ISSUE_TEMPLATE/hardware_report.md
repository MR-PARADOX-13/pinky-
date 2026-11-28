---
name: Hardware compatibility report
about: Tell us how Pinky Flow's STT backends behave on your machine
title: "[hardware] "
labels: hardware
---

<!--
This helps us move backends between UNTESTED, TESTED, and COMMUNITY-TESTED
in docs/HARDWARE_COMPATIBILITY.md with real evidence instead of guesses.
Thank you for running this.
-->

## Diagnose output

Run this and paste the full output below. It contains no personal data
(no usernames, no absolute paths, no serial numbers) — verified by
`tests/test_diagnose.py::test_report_contains_no_personal_data`, so it's
safe to paste here as-is.

```bash
pinky-flow diagnose --json
```

```json
(paste here)
```

## What you expected vs. what happened

<!-- e.g. "Expected openvino_gpu to be selected and used; faster_whisper_cpu
was selected instead" or "faster_whisper_cuda crashed on load" -->

## Anything the JSON above doesn't capture

<!-- distro/kernel version if relevant, driver versions you installed
manually (e.g. the Intel NPU driver steps in HARDWARE_COMPATIBILITY.md §6),
anything unusual about your setup -->
