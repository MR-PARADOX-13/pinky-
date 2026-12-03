"""Pinky Flow: offline system-wide dictation engine."""
import os

# Importing openvino loads openvino.tools.ovc, which sends usage telemetry to
# Google Analytics unless opted out. Flow promises no network traffic, so opt
# out before any submodule can import openvino.
os.environ.setdefault("OPENVINO_TELEMETRY_OPTOUT", "1")
