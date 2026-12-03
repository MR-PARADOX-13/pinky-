"""Runs the GNOME Shell indicator's pure-logic tests under gjs."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(shutil.which("gjs") is None, reason="gjs not installed")
def test_indicator_logic_under_gjs():
    result = subprocess.run(["gjs", "-m", str(ROOT / "tests" / "js" / "test_indicator.js")],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0 and result.stdout.strip().endswith("ok"), result.stdout + result.stderr
