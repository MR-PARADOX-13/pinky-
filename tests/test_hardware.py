"""Scanner tests: mocked /proc, /sys, /dev and missing tools. Every probe
must degrade to a safe default, never raise — a machine with no GPU, no
lspci, no nvidia-smi and no openvino installed must still scan cleanly.
"""

from unittest.mock import patch, MagicMock

import pytest

from flow.hardware import scanner
from flow.hardware.profile import CPUInfo, GPUInfo, NPUInfo, HardwareProfile


FAKE_CPUINFO = """\
processor\t: 0
vendor_id\t: GenuineIntel
model name\t: Intel(R) Core(TM) Ultra 7 258V
core id\t\t: 0
flags\t\t: fpu vme avx2 sse4_2

processor\t: 1
vendor_id\t: GenuineIntel
model name\t: Intel(R) Core(TM) Ultra 7 258V
core id\t\t: 1
flags\t\t: fpu vme avx2 sse4_2
"""


def test_scan_cpu_parses_real_format(tmp_path):
    cpuinfo = tmp_path / "cpuinfo"
    cpuinfo.write_text(FAKE_CPUINFO)

    with patch("flow.hardware.scanner.Path") as mock_path_cls:
        mock_path_cls.return_value = cpuinfo
        info = scanner.scan_cpu()

    assert info.vendor == "intel"
    assert info.model == "Intel(R) Core(TM) Ultra 7 258V"
    assert info.cores == 2
    assert info.threads == 2
    assert "avx2" in info.features
    assert "avx512f" not in info.features


def test_scan_cpu_never_raises_on_missing_file():
    with patch("flow.hardware.scanner.Path", side_effect=FileNotFoundError):
        info = scanner.scan_cpu()

    assert info == CPUInfo()  # all defaults


def test_scan_cpu_never_raises_on_garbage_content(tmp_path):
    cpuinfo = tmp_path / "cpuinfo"
    cpuinfo.write_text("not even close to real /proc/cpuinfo format\x00\xff")

    with patch("flow.hardware.scanner.Path") as mock_path_cls:
        mock_path_cls.return_value = cpuinfo
        info = scanner.scan_cpu()

    assert info.model == "unknown"


def test_scan_memory_never_raises_when_meminfo_missing():
    with patch("flow.hardware.scanner.Path", side_effect=FileNotFoundError):
        total, available = scanner.scan_memory()

    assert total == 0.0
    assert available == 0.0


def test_scan_disk_free_handles_unwritable_path():
    with patch("flow.hardware.scanner.Path") as mock_path_cls:
        mock_path_cls.return_value.mkdir.side_effect = PermissionError
        free = scanner.scan_disk_free("/root/forbidden")

    assert free == 0.0


def test_scan_gpus_returns_empty_when_no_drm():
    with patch("flow.hardware.scanner.Path") as mock_path_cls:
        mock_path_cls.return_value.exists.return_value = False
        gpus = scanner.scan_gpus()

    assert gpus == []


def test_scan_gpus_never_raises_when_lspci_missing():
    with patch("flow.hardware.scanner.shutil.which", return_value=None):
        gpus = scanner.scan_gpus()  # real /sys/class/drm, but no lspci for names

    assert isinstance(gpus, list)
    assert all(gpu.name == "" for gpu in gpus)  # no lspci -> no human-readable name


def test_scan_npu_false_when_no_device_node_and_no_openvino():
    with patch("pathlib.Path.glob", return_value=iter([])):
        info = scanner.scan_npu(openvino_devices=[])

    assert info == NPUInfo(device_node_present=False, openvino_sees_npu=False)


def test_scan_npu_true_when_openvino_reports_npu():
    with patch("pathlib.Path.glob", return_value=iter(["accel0"])):
        info = scanner.scan_npu(openvino_devices=["CPU", "NPU"])

    assert info.openvino_sees_npu is True


def test_scan_nvidia_absent_when_no_nvidia_smi():
    with patch("flow.hardware.scanner.shutil.which", return_value=None):
        present, driver, cuda_count = scanner.scan_nvidia()

    assert present is False
    assert driver == ""
    # cuda_count still probed via ctranslate2 independently of nvidia-smi
    assert isinstance(cuda_count, int)


def test_scan_nvidia_never_raises_when_ctranslate2_throws():
    with patch("flow.hardware.scanner.shutil.which", return_value=None):
        with patch.dict("sys.modules", {"ctranslate2": MagicMock(get_cuda_device_count=MagicMock(side_effect=RuntimeError("no driver")))}):
            present, driver, cuda_count = scanner.scan_nvidia()

    assert cuda_count == 0


@pytest.fixture
def isolated_openvino_cache():
    """Temporarily clears scan_openvino()'s memoization so a test can
    exercise the 'not yet probed' path, then restores whatever real value
    was cached before - never leaves it at None. Resetting to None and
    leaving it there would force some *later* test's real scan.scan() to
    construct a second openvino.Core() in this process, which segfaults
    (see the module docstring in scanner.py); save/restore avoids that."""
    original = scanner._openvino_cache
    scanner._openvino_cache = None
    try:
        yield
    finally:
        scanner._openvino_cache = original


def test_scan_openvino_never_raises_when_not_installed(isolated_openvino_cache):
    with patch.dict("sys.modules", {"openvino": None}):
        devices, has_npu = scanner.scan_openvino()

    assert devices == []
    assert has_npu is False


def test_scan_openvino_is_memoized(isolated_openvino_cache):
    calls = {"n": 0}

    def fake_read():
        calls["n"] += 1
        return (["CPU"], False)

    with patch.object(scanner, "_safe", side_effect=lambda fn, default: fake_read()):
        scanner.scan_openvino()
        scanner.scan_openvino()
        scanner.scan_openvino()

    assert calls["n"] == 1  # only probed once, cached after that


def test_full_scan_never_raises_with_everything_missing(tmp_path, isolated_openvino_cache):
    """The 'nothing on this machine' case: no GPU, no lspci, no nvidia-smi,
    no openvino importable, no /dev/accel*. Must return a valid, if empty,
    HardwareProfile — never an exception."""

    with patch("flow.hardware.scanner.Path", side_effect=FileNotFoundError), \
         patch("flow.hardware.scanner.shutil.which", return_value=None), \
         patch.dict("sys.modules", {"openvino": None, "ctranslate2": None}):
        profile = scanner.scan(model_cache_dir=str(tmp_path))

    assert isinstance(profile, HardwareProfile)


def test_profile_to_dict_is_json_serializable(tmp_path):
    import json

    profile = scanner.scan(model_cache_dir=str(tmp_path))
    serialized = json.dumps(profile.to_dict())

    assert "cpu" in json.loads(serialized)
