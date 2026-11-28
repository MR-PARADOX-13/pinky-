"""Typed, JSON-serializable description of the machine Pinky is running on.

No personal data (no usernames, no absolute paths, no serial numbers) so
`pinky-flow diagnose --json` is safe to paste into a public bug report.
"""

from dataclasses import dataclass, field, asdict


@dataclass
class CPUInfo:
    vendor: str = "unknown"
    model: str = "unknown"
    cores: int = 0
    threads: int = 0
    # Subset of flags that change which compute_type/model size makes sense.
    features: list = field(default_factory=list)


@dataclass
class GPUInfo:
    vendor: str  # "intel", "amd", "nvidia", "unknown"
    name: str
    pci_id: str = ""


@dataclass
class NPUInfo:
    device_node_present: bool = False  # /dev/accel* exists (kernel driver loaded)
    openvino_sees_npu: bool = False  # userspace driver installed and OpenVINO enumerates it


@dataclass
class HardwareProfile:
    cpu: CPUInfo = field(default_factory=CPUInfo)
    ram_total_gb: float = 0.0
    ram_available_gb: float = 0.0
    disk_free_gb: float = 0.0  # free space where STT models are cached
    gpus: list = field(default_factory=list)  # list[GPUInfo]
    npu: NPUInfo = field(default_factory=NPUInfo)
    session_type: str = "unknown"  # "x11", "wayland", "unknown"
    openvino_devices: list = field(default_factory=list)  # e.g. ["CPU", "GPU"]
    nvidia_smi_present: bool = False
    nvidia_driver_version: str = ""
    cuda_device_count: int = 0

    def to_dict(self) -> dict:
        return asdict(self)
