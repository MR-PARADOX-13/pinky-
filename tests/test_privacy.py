"""Flow must not send anything over the network on its own."""

import os
import subprocess
import sys


def test_importing_flow_opts_out_of_openvino_telemetry():
    import flow  # noqa: F401

    assert os.environ["OPENVINO_TELEMETRY_OPTOUT"] == "1"


def test_hardware_scan_does_not_fork_a_telemetry_sender():
    # openvino_telemetry sends via multiprocessing.Process (fork); with the
    # opt-out in place no fork happens, so no fork DeprecationWarning either.
    env = {k: v for k, v in os.environ.items() if k != "OPENVINO_TELEMETRY_OPTOUT"}
    result = subprocess.run(
        [sys.executable, "-W", "always::DeprecationWarning", "-c", "from flow.hardware import scan; scan()"],
        capture_output=True, text=True, env=env, timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert "os.fork" not in result.stderr and "multi-threaded" not in result.stderr
