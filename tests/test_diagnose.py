"""Tests for the diagnose report: structure, JSON-safety, no personal data."""

import json

from flow.stt.diagnose import run_diagnosis, format_report


def test_run_diagnosis_returns_expected_keys():
    report = run_diagnosis(model_size="base.en")

    assert set(report.keys()) == {
        "hardware", "model_size", "backends", "selection_log", "selected", "benchmark", "hotkey",
    }
    assert report["model_size"] == "base.en"


def test_run_diagnosis_lists_every_registered_backend():
    from flow.stt.backends import BACKENDS

    report = run_diagnosis(model_size="base.en")
    names = {b["name"] for b in report["backends"]}

    assert len(report["backends"]) == len(BACKENDS)
    assert "faster_whisper_cpu" in names


def test_run_diagnosis_always_selects_something_working():
    """faster_whisper_cpu must always be selectable - the registry's
    guaranteed final fallback."""
    report = run_diagnosis(model_size="base.en")

    assert report["selected"] is not None
    assert report["benchmark"] is not None
    assert "error" not in report["benchmark"]


def test_run_diagnosis_benchmark_has_expected_fields():
    report = run_diagnosis(model_size="base.en")
    bench = report["benchmark"]

    for key in ("clip_duration_s", "load_time_s", "infer_time_s",
                "real_time_factor", "peak_rss_mb", "sample_transcript"):
        assert key in bench


def test_report_is_json_serializable():
    report = run_diagnosis(model_size="base.en")
    serialized = json.dumps(report)  # raises if anything isn't JSON-safe
    assert json.loads(serialized)["model_size"] == "base.en"


def test_report_contains_no_personal_data():
    report = run_diagnosis(model_size="base.en")
    serialized = json.dumps(report).lower()

    import getpass
    username = getpass.getuser().lower()
    assert username not in serialized
    assert "/home/" not in serialized
    assert str(__import__("pathlib").Path.home()).lower() not in serialized


def test_format_report_produces_readable_text():
    report = run_diagnosis(model_size="base.en")
    text = format_report(report)

    assert "Pinky Flow Hardware & Backend Diagnosis" in text
    assert "Backends:" in text
    assert "Selected backend:" in text
    assert "Benchmark" in text
