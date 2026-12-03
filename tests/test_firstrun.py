import numpy as np
from unittest.mock import patch

from flow import firstrun
from flow.models.manager import CATALOG


def test_every_catalog_model_has_a_tradeoff_description():
    assert set(firstrun.TRADEOFFS) == set(CATALOG)


def test_done_marker_round_trip(tmp_path):
    with patch.object(firstrun, "FIRST_RUN_DONE_PATH", tmp_path / "pinky" / "done"):
        assert not firstrun.is_done()
        firstrun.mark_done()
        assert firstrun.is_done()


def test_usable_model_never_downloads():
    with patch("flow.models.manager.get_active_model_path", return_value=None), \
         patch("faster_whisper.utils.download_model", side_effect=RuntimeError("not cached")) as dl:
        assert firstrun.usable_model() is None
    assert dl.call_args.kwargs["local_files_only"] is True


def test_microphone_check_reports_silence_and_sound():
    devices = [{"name": "Laptop mic", "is_default": True}]
    with patch("flow.audio.capture.list_input_devices", return_value=devices):
        ok, message = firstrun.check_microphone(record=lambda n: np.zeros(n))
        assert not ok and "silent" in message
        ok, message = firstrun.check_microphone(record=lambda n: np.full(n, 0.5))
        assert ok and "Laptop mic works (peak level 50%)" in message


def test_microphone_check_reports_errors_instead_of_raising():
    with patch("flow.audio.capture.list_input_devices", side_effect=OSError("no PortAudio")):
        ok, message = firstrun.check_microphone(record=lambda n: np.zeros(n))
    assert not ok and "no PortAudio" in message
