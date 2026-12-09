"""Dictation languages offered in Preferences.

Whisper transcribes ~99 languages; this is the subset Pinky Flow offers. Only
English has been measured with Pinky Flow (docs/BENCHMARKS.md), so every other
entry is shown as untested. Speech is transcribed in the language spoken,
never translated. Any language but English needs a multilingual model.
"""

LANGUAGES = {
    "en": "English",
    "auto": "Detect automatically",
    "hi": "Hindi",
    "te": "Telugu",
    "ta": "Tamil",
    "kn": "Kannada",
    "ml": "Malayalam",
    "mr": "Marathi",
    "bn": "Bengali",
    "gu": "Gujarati",
    "pa": "Punjabi",
    "ur": "Urdu",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "it": "Italian",
    "pt": "Portuguese",
    "nl": "Dutch",
    "ru": "Russian",
    "ar": "Arabic",
    "zh": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
}

MEASURED = {"en"}

