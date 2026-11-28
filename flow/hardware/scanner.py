"""
Read-only hardware scan: no root, no installs, fast (<1 s on this machine).

Every probe is wrapped so one failing/missing tool (no nvidia-smi, no
lspci, no openvino) never crashes the scan or the caller — it just leaves
that field at its empty default. Used by `pinky-flow diagnose` and by the
STT backend registry to decide what's actually usable.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

from flow.hardware.profile import CPUInfo, GPUInfo, NPUInfo, HardwareProfile

# PCI vendor IDs (standard, from pci.ids).
_PCI_VENDORS = {
    "0x8086": "intel",
    "0x1002": "amd",
    "0x1022": "amd",
    "0x10de": "nvidia",
}

_INTERESTING_CPU_FLAGS = ["avx2", "avx512f", "amx_tile", "amx_int8", "amx_bf16"]


def _safe(fn, default):
    try:
        return fn()
    except Exception:
        return default


def scan_cpu() -> CPUInfo:
    def _read():
        text = Path("/proc/cpuinfo").read_text()
        model_match = re.search(r"^model name\s*:\s*(.+)$", text, re.MULTILINE)
        vendor_match = re.search(r"^vendor_id\s*:\s*(.+)$", text, re.MULTILINE)
        flags_match = re.search(r"^flags\s*:\s*(.+)$", text, re.MULTILINE)

        flags = set(flags_match.group(1).split()) if flags_match else set()
        features = [f for f in _INTERESTING_CPU_FLAGS if f in flags]

        vendor_id = vendor_match.group(1).strip() if vendor_match else ""
        vendor = {
            "GenuineIntel": "intel",
            "AuthenticAMD": "amd",
        }.get(vendor_id, "unknown")

        threads = text.count("processor\t:")
        core_ids = set(re.findall(r"^core id\s*:\s*(\d+)$", text, re.MULTILINE))
        cores = len(core_ids) or threads

        return CPUInfo(
            vendor=vendor,
            model=model_match.group(1).strip() if model_match else "unknown",
            cores=cores,
            threads=threads,
            features=features,
        )

    return _safe(_read, CPUInfo())


def scan_memory() -> tuple:
    """Returns (ram_total_gb, ram_available_gb)."""

    def _read():
        text = Path("/proc/meminfo").read_text()
        total_kb = int(re.search(r"^MemTotal:\s*(\d+)", text, re.MULTILINE).group(1))
        avail_kb = int(re.search(r"^MemAvailable:\s*(\d+)", text, re.MULTILINE).group(1))
        return total_kb / 1024 / 1024, avail_kb / 1024 / 1024

    return _safe(_read, (0.0, 0.0))


def scan_disk_free(path) -> float:
    """Free space (GB) on the filesystem holding `path` (created if missing)."""

    def _read():
        Path(path).mkdir(parents=True, exist_ok=True)
        usage = shutil.disk_usage(path)
        return usage.free / 1024 / 1024 / 1024

    return _safe(_read, 0.0)


def scan_gpus() -> list:
    """GPU vendor/model via /sys/class/drm (primary) and lspci (names)."""

    def _from_sysfs():
        gpus = []
        drm = Path("/sys/class/drm")
        if not drm.exists():
            return gpus

        seen_pci = set()
        for card in sorted(drm.glob("card[0-9]*")):
            if "-" in card.name:  # skip connector entries like card1-DP-1
                continue
            device_dir = card / "device"
            vendor_file = device_dir / "vendor"
            device_file = device_dir / "device"
            if not vendor_file.exists():
                continue

            vendor_hex = vendor_file.read_text().strip().lower()
            device_hex = device_file.read_text().strip().lower() if device_file.exists() else ""
            pci_id = f"{vendor_hex[2:]}:{device_hex[2:]}" if device_hex else vendor_hex[2:]

            if pci_id in seen_pci:
                continue
            seen_pci.add(pci_id)

            gpus.append(GPUInfo(
                vendor=_PCI_VENDORS.get(vendor_hex, "unknown"),
                name="",  # filled in from lspci below if available
                pci_id=pci_id,
            ))
        return gpus

    gpus = _safe(_from_sysfs, [])

    def _names_from_lspci():
        if not shutil.which("lspci"):
            return {}
        out = subprocess.run(
            ["lspci", "-nn"], capture_output=True, text=True, timeout=2
        ).stdout
        names = {}
        for line in out.splitlines():
            if not re.search(r"VGA compatible controller|3D controller|Display controller", line):
                continue
            ids = re.search(r"\[([0-9a-f]{4}):([0-9a-f]{4})\]", line)
            name = re.sub(r"\s*\[[0-9a-f]{4}:[0-9a-f]{4}\].*$", "", line.split(": ", 1)[-1])
            if ids:
                names[f"{ids.group(1)}:{ids.group(2)}"] = name.strip()
        return names

    names = _safe(_names_from_lspci, {})
    for gpu in gpus:
        if gpu.pci_id in names:
            gpu.name = names[gpu.pci_id]

    return gpus


_openvino_cache = None  # memoized (devices, npu_present); see docstring below.


def scan_openvino() -> tuple:
    """Returns (available_devices, npu_present).

    Memoized for the life of the process: constructing a second
    `openvino.Core()` SEGFAULTS on this openvino build (2026.4.1), even
    sequentially with the first one already out of scope (reproduced with
    a two-line repro, nothing to do with this scanner's code). This makes
    `ov.Core()` a once-per-process resource here. `openvino_genai.*Pipeline`
    classes are unaffected and safe to construct repeatedly (verified
    separately) — only the raw `Core()` binding is fragile, so nothing
    else in this codebase should call it directly; read
    HardwareProfile.openvino_devices instead.
    """
    global _openvino_cache

    if _openvino_cache is None:
        def _read():
            import openvino as ov
            devices = list(ov.Core().available_devices)
            return devices, "NPU" in devices

        _openvino_cache = _safe(_read, ([], False))

    return _openvino_cache


def scan_npu(openvino_devices=None) -> NPUInfo:
    device_present = _safe(lambda: any(Path("/dev").glob("accel*")), False)
    npu_in_openvino = openvino_devices is not None and "NPU" in openvino_devices

    return NPUInfo(
        device_node_present=device_present,
        openvino_sees_npu=npu_in_openvino,
    )


def scan_session_type() -> str:
    return os.environ.get("XDG_SESSION_TYPE", "unknown")


def scan_nvidia() -> tuple:
    """Returns (nvidia_smi_present, driver_version, cuda_device_count)."""

    def _smi():
        if not shutil.which("nvidia-smi"):
            return False, ""
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=2,
        ).stdout.strip()
        return True, out.splitlines()[0] if out else ""

    present, driver = _safe(_smi, (False, ""))

    def _cuda_count():
        import ctranslate2
        return ctranslate2.get_cuda_device_count()

    cuda_count = _safe(_cuda_count, 0)

    return present, driver, cuda_count


def scan(model_cache_dir="models") -> HardwareProfile:
    """Run every probe and return a complete HardwareProfile. Never raises."""

    ram_total, ram_available = scan_memory()
    nvidia_present, nvidia_driver, cuda_count = scan_nvidia()
    openvino_devices, _ = scan_openvino()

    return HardwareProfile(
        cpu=scan_cpu(),
        ram_total_gb=round(ram_total, 1),
        ram_available_gb=round(ram_available, 1),
        disk_free_gb=round(scan_disk_free(model_cache_dir), 1),
        gpus=scan_gpus(),
        npu=scan_npu(openvino_devices),
        session_type=scan_session_type(),
        openvino_devices=openvino_devices,
        nvidia_smi_present=nvidia_present,
        nvidia_driver_version=nvidia_driver,
        cuda_device_count=cuda_count,
    )
