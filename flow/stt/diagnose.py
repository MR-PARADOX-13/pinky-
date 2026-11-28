"""
`pinky-flow diagnose`: hardware profile, every backend's availability,
the selected backend, and a short benchmark on a bundled sample clip.

No personal data: HardwareProfile has no usernames, absolute paths or
serial numbers, so --json output is safe to paste into a bug report.
"""

import json
import resource
import time
import wave
from pathlib import Path

from flow.hardware import scan
from flow.hotkeys.status import read_status
from flow.stt.backends import BACKENDS
from flow.stt.selector import STTSelector, recommend_model_size, NoBackendAvailableError

SAMPLE_CLIP = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "speech_en.wav"


def _hotkey_report() -> dict:
    """Active trigger for `pinky-flow diagnose`. Prefers the running
    service's own record (flow/hotkeys/status.py) - diagnose is a
    separate process and has no D-Bus round trip to ask it live. Falls
    back to a bare capability probe (is the portal interface even on
    the bus right now?) when the service has never run."""
    status = read_status()
    if status:
        return {
            "trigger": status["trigger"],
            "bound_key": status["bound_key"],
            "source": "last registered by the running service",
        }

    try:
        import dbus
        bus = dbus.SessionBus()
        obj = bus.get_object("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop")
        dbus.Interface(obj, "org.freedesktop.portal.GlobalShortcuts")
        return {"trigger": "portal", "bound_key": None, "source": "capability probe (service not run yet)"}
    except Exception:
        return {"trigger": "cli_fallback", "bound_key": None, "source": "capability probe (service not run yet)"}


def _load_sample_clip():
    with wave.open(str(SAMPLE_CLIP)) as wav:
        import numpy as np
        pcm = np.frombuffer(wav.readframes(wav.getnframes()), dtype="int16")
        duration = wav.getnframes() / wav.getframerate()
    return pcm.astype("float32") / 32768, duration


def run_diagnosis(model_size=None, as_json=False):
    """Returns a plain dict with the full diagnosis. Printing is the
    caller's job (see flow/cli.py) so this stays unit-testable."""

    profile = scan()
    model_size = model_size or recommend_model_size(profile)

    backend_reports = []
    for backend_cls in BACKENDS:
        backend = backend_cls()
        available, reason = backend.is_available(profile)
        backend_reports.append({
            "name": backend.name,
            "available": available,
            "reason": reason,
            "priority": backend.priority(profile) if available else None,
            "supported_hardware": backend.supported_hardware,
        })

    log_lines = []
    selector = STTSelector(profile, on_log=log_lines.append)

    benchmark = None
    selected = None
    try:
        audio, duration_s = _load_sample_clip()

        rss_before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

        t0 = time.time()
        backend = selector.select_and_load(model_size, config={"hotwords": None})
        load_time = time.time() - t0

        t0 = time.time()
        text = backend.transcribe(audio)
        infer_time = time.time() - t0

        rss_after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

        selected = {"name": backend.name, "device_used": backend.device_used}
        benchmark = {
            "clip_duration_s": round(duration_s, 2),
            "load_time_s": round(load_time, 2),
            "infer_time_s": round(infer_time, 2),
            "real_time_factor": round(infer_time / duration_s, 3),
            "peak_rss_mb": round(rss_after / 1024, 1),
            "sample_transcript": text,
        }
    except NoBackendAvailableError as error:
        benchmark = {"error": str(error)}

    return {
        "hardware": profile.to_dict(),
        "model_size": model_size,
        "backends": backend_reports,
        "selection_log": log_lines,
        "selected": selected,
        "benchmark": benchmark,
        "hotkey": _hotkey_report(),
    }


def format_report(report: dict) -> str:
    """Human-readable rendering of run_diagnosis()'s output."""

    lines = []
    lines.append("=" * 60)
    lines.append("Pinky Flow Hardware & Backend Diagnosis")
    lines.append("=" * 60)

    hw = report["hardware"]
    lines.append(f"\nCPU: {hw['cpu']['model']} ({hw['cpu']['vendor']}), "
                  f"{hw['cpu']['cores']} cores / {hw['cpu']['threads']} threads, "
                  f"features: {', '.join(hw['cpu']['features']) or 'none detected'}")
    lines.append(f"RAM: {hw['ram_total_gb']} GB total, {hw['ram_available_gb']} GB available")
    lines.append(f"Disk free (model cache): {hw['disk_free_gb']} GB")
    for gpu in hw["gpus"]:
        lines.append(f"GPU: {gpu['vendor']} {gpu['name']} [{gpu['pci_id']}]")
    if not hw["gpus"]:
        lines.append("GPU: none detected")
    lines.append(f"NPU: device node present={hw['npu']['device_node_present']}, "
                  f"OpenVINO sees it={hw['npu']['openvino_sees_npu']}")
    lines.append(f"Session: {hw['session_type']}")
    lines.append(f"OpenVINO devices: {hw['openvino_devices'] or 'openvino not importable'}")
    lines.append(f"NVIDIA: nvidia-smi present={hw['nvidia_smi_present']}, "
                  f"CUDA devices={hw['cuda_device_count']}")

    hotkey = report["hotkey"]
    lines.append(f"\nHotkey trigger: {hotkey['trigger']} "
                  f"(bound key: {hotkey['bound_key'] or 'none/pending'}, {hotkey['source']})")

    lines.append(f"\nRecommended/selected model size: {report['model_size']}")

    lines.append("\nBackends:")
    for b in report["backends"]:
        status = f"available (priority {b['priority']})" if b["available"] else "unavailable"
        lines.append(f"  [{status:28s}] {b['name']:22s} {b['reason']}")
        if b["supported_hardware"]:
            lines.append(f"  {'':31s} hardware: {b['supported_hardware']}")

    lines.append("\nSelection log:")
    for line in report["selection_log"]:
        lines.append(f"  {line}")

    if report["selected"]:
        lines.append(f"\nSelected backend: {report['selected']['name']} "
                      f"(device_used={report['selected']['device_used']})")

    bench = report["benchmark"]
    if bench and "error" not in bench:
        lines.append("\nBenchmark (bundled sample clip):")
        lines.append(f"  Clip duration:     {bench['clip_duration_s']} s")
        lines.append(f"  Load time:         {bench['load_time_s']} s")
        lines.append(f"  Inference time:    {bench['infer_time_s']} s")
        lines.append(f"  Real-time factor:  {bench['real_time_factor']}")
        lines.append(f"  Peak RSS:          {bench['peak_rss_mb']} MB")
        lines.append(f"  Sample transcript: {bench['sample_transcript']}")
    elif bench:
        lines.append(f"\nBenchmark FAILED: {bench['error']}")

    lines.append("=" * 60)
    return "\n".join(lines)
