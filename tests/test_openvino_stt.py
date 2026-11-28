"""Tests for OpenVINOWhisperSTT. Mocked — no real model files needed here;
tests/manual/benchmark_stt.py exercises the real models downloaded to models/.
"""

import json
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from flow.stt.openvino_whisper import OpenVINOWhisperSTT


def _model_dir(tmp_path, is_multilingual=True):
    path = tmp_path / "fake-model"
    path.mkdir()
    (path / "generation_config.json").write_text(
        json.dumps({"is_multilingual": is_multilingual})
    )
    return path


def test_loads_on_requested_device(tmp_path):
    model_dir = _model_dir(tmp_path)

    with patch("flow.stt.openvino_whisper.ov_genai.WhisperPipeline") as mock_pipeline:
        mock_pipeline.return_value = MagicMock()
        stt = OpenVINOWhisperSTT(model_dir, device="CPU")

        assert stt.device_used == "CPU"
        mock_pipeline.assert_called_once()
        assert mock_pipeline.call_args[0][1] == "CPU"


def test_gpu_load_failure_falls_back_to_cpu_and_is_visible(tmp_path, capsys):
    model_dir = _model_dir(tmp_path)

    with patch("flow.stt.openvino_whisper.ov_genai.WhisperPipeline") as mock_pipeline:
        mock_pipeline.side_effect = [RuntimeError("GPU compile failed"), MagicMock()]

        stt = OpenVINOWhisperSTT(model_dir, device="GPU")

        assert stt.device_used == "CPU"
        assert stt.requested_device == "GPU"
        assert "falling back to CPU" in capsys.readouterr().out


def test_cpu_load_failure_raises(tmp_path):
    model_dir = _model_dir(tmp_path)

    with patch("flow.stt.openvino_whisper.ov_genai.WhisperPipeline") as mock_pipeline:
        mock_pipeline.side_effect = RuntimeError("no CPU plugin")

        with pytest.raises(RuntimeError):
            OpenVINOWhisperSTT(model_dir, device="CPU")


def test_multilingual_model_sets_language_and_task(tmp_path):
    model_dir = _model_dir(tmp_path, is_multilingual=True)

    with patch("flow.stt.openvino_whisper.ov_genai.WhisperPipeline") as mock_pipeline:
        mock_pipe = MagicMock()
        mock_config = MagicMock()
        mock_pipe.get_generation_config.return_value = mock_config
        mock_pipeline.return_value = mock_pipe

        stt = OpenVINOWhisperSTT(model_dir, device="CPU", language="en", task="transcribe")
        config = stt._config(language=None, hotwords=None)

        assert config.language == "en"
        assert config.task == "transcribe"


def test_english_only_model_does_not_set_language_or_task(tmp_path):
    """.en models reject an explicit language (not multilingual), matching
    the real 'Cannot specify language for not multilingual model' error."""
    model_dir = _model_dir(tmp_path, is_multilingual=False)

    with patch("flow.stt.openvino_whisper.ov_genai.WhisperPipeline") as mock_pipeline:
        mock_pipe = MagicMock()
        mock_config = MagicMock()
        mock_pipe.get_generation_config.return_value = mock_config
        mock_pipeline.return_value = mock_pipe

        stt = OpenVINOWhisperSTT(model_dir, device="CPU", language="en")

        # language/task must never be assigned on a non-multilingual model,
        # or openvino_genai raises "Cannot specify language for not
        # multilingual model" (the real error this test guards against).
        mock_config.language = "UNSET_SENTINEL"
        mock_config.task = "UNSET_SENTINEL"
        stt._config(language=None, hotwords=None)

        assert mock_config.language == "UNSET_SENTINEL"
        assert mock_config.task == "UNSET_SENTINEL"


def test_hotwords_applied_when_set(tmp_path):
    model_dir = _model_dir(tmp_path)

    with patch("flow.stt.openvino_whisper.ov_genai.WhisperPipeline") as mock_pipeline:
        mock_pipe = MagicMock()
        mock_config = MagicMock()
        mock_pipe.get_generation_config.return_value = mock_config
        mock_pipeline.return_value = mock_pipe

        stt = OpenVINOWhisperSTT(model_dir, device="CPU", hotwords="Pinky RGUKT")
        config = stt._config(language=None, hotwords=None)

        assert config.hotwords == "Pinky RGUKT"


def test_transcribe_returns_empty_string_for_none_or_empty_audio(tmp_path):
    model_dir = _model_dir(tmp_path)

    with patch("flow.stt.openvino_whisper.ov_genai.WhisperPipeline") as mock_pipeline:
        mock_pipeline.return_value = MagicMock()
        stt = OpenVINOWhisperSTT(model_dir, device="CPU")

        assert stt.transcribe(None) == ""
        assert stt.transcribe(np.zeros(0, dtype=np.float32)) == ""


def test_transcribe_falls_back_to_cpu_on_gpu_runtime_error(tmp_path, capsys):
    model_dir = _model_dir(tmp_path)

    with patch("flow.stt.openvino_whisper.ov_genai.WhisperPipeline") as mock_pipeline:
        mock_gpu_pipe = MagicMock()
        mock_gpu_pipe.generate.side_effect = RuntimeError("Not Implemented")
        mock_gpu_pipe.get_generation_config.return_value = MagicMock()

        mock_cpu_pipe = MagicMock()
        mock_cpu_pipe.generate.return_value = "fallback text"
        mock_cpu_pipe.get_generation_config.return_value = MagicMock()

        mock_pipeline.side_effect = [mock_gpu_pipe, mock_cpu_pipe]

        stt = OpenVINOWhisperSTT(model_dir, device="GPU")
        assert stt.device_used == "GPU"

        text = stt.transcribe(np.ones(1600, dtype=np.float32))

        assert text == "fallback text"
        assert stt.device_used == "CPU"
        assert "inference failed" in capsys.readouterr().out
