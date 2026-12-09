"""First-run checks (no UI): is setup done, which model to suggest, does the
microphone hear anything. flow/ui/firstrun.py is the window on top of this."""

from typing import Optional

import numpy as np

from config import FIRST_RUN_DONE_PATH, SAMPLE_RATE, WHISPER_MODEL

# Plain-language trade-offs shown next to each catalog model.
TRADEOFFS = {
    "tiny.en": "Fastest, least accurate. For older or low-memory computers.",
    "base.en": "Fast with good accuracy. A safe default.",
    "distil-small.en": "Close to small.en accuracy, quicker.",
    "small.en": "More accurate, slower. Best with 16 GB RAM or more.",
    "base": "For languages other than English. Fast; low accuracy outside English.",
    "small": "For languages other than English. Better accuracy, slower.",
    "large-v3-turbo": "Most accurate and multilingual, slowest. Needs a fast computer.",
}


def is_done() -> bool:
    return FIRST_RUN_DONE_PATH.exists()


def mark_done() -> None:
    FIRST_RUN_DONE_PATH.parent.mkdir(parents=True, exist_ok=True)
    FIRST_RUN_DONE_PATH.touch()


def usable_model() -> Optional[str]:
    """Name of the model dictation would use right now, or None if none is
    installed. Never downloads."""
    from flow.models.manager import get_active, get_active_model_path

    if get_active_model_path():
        return get_active()
    try:
        from faster_whisper.utils import download_model

        download_model(WHISPER_MODEL, local_files_only=True)
        return WHISPER_MODEL
    except Exception:
        return None


def recommended_model() -> str:
    from flow.hardware import scan
    from flow.stt.selector import recommend_model_size

    return recommend_model_size(scan())


def check_microphone(seconds: float = 1.5, record=None) -> tuple[bool, str]:
    """Records briefly from the default input. Returns (heard_something, message)."""
    import sounddevice as sd

    record = record or (lambda n: (sd.rec(n, samplerate=SAMPLE_RATE, channels=1, dtype="float32"), sd.wait())[0])
    try:
        from flow.audio.capture import list_input_devices

        default = next((d["name"] for d in list_input_devices() if d["is_default"]), "default microphone")
        audio = np.asarray(record(int(SAMPLE_RATE * seconds)))
    except Exception as error:
        return False, f"Could not open the microphone: {error}"
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak < 0.01:
        return False, f"{default} is silent. Check it isn't muted and the input volume is up."
    return True, f"{default} works (peak level {peak:.0%})."
