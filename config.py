import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


APP_NAME = "Pinky"
VERSION = "3.0.0"

# ------------------------------------------------------------
# PATHS
# ------------------------------------------------------------

# shortcut: repo-relative paths (existing memory/pinky.db lives here); move to XDG with migration in the snap phase.
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DOCUMENTS_DIR = DATA_DIR / "documents"
SCREENSHOTS_DIR = DATA_DIR / "screenshots"
MEMORY_DIR = BASE_DIR / "memory"

# ------------------------------------------------------------
# AUDIO
# ------------------------------------------------------------

SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK_SIZE = 512
MIN_RECORDING_SECONDS = 0.3

# Microphone: unset = system default; otherwise an index or a name substring from `python -m flow.audio.devices`.
INPUT_DEVICE = os.getenv("PINKY_INPUT_DEVICE") or None

# Hard limit so the microphone is never left open.
MAX_RECORDING_SECONDS = 120

# Voice activity detection (Silero, bundled with faster-whisper).
VAD_THRESHOLD = 0.5
# Padding kept around speech so first/last words aren't clipped.
VAD_SPEECH_PAD_MS = 300

# Controller endpointing: silence duration after speech detected before auto-stop.
# Manual stop (hotkey) always takes precedence; this only matters if not using hotkey.
# None = never auto-stop on silence (full manual control).
ENDPOINTING_SILENCE_AFTER_SPEECH = 1.0
# Never timeout if user stays silent without speaking (full manual control).
NO_SPEECH_TIMEOUT = None

# ------------------------------------------------------------
# SPEECH TO TEXT
# ------------------------------------------------------------

WHISPER_MODEL = "base.en"
WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = "int8"
# Pinned instead of auto-detected: detection on short clips picks wrong languages. None = auto.
WHISPER_LANGUAGE = "en"
WHISPER_BEAM_SIZE = 5

# User-editable: one phrase/name per line, fed to Whisper as `hotwords` to bias
# decoding toward proper nouns without being spoken out loud. Created with
# sensible defaults on first run if missing.
VOCABULARY_PATH = Path.home() / ".config" / "pinky" / "vocabulary.txt"

# User-editable: "wrong => right" per line, applied after transcription.
# Case-aware, whole-word only. Created with sensible defaults if missing.
REPLACEMENTS_PATH = Path.home() / ".config" / "pinky" / "replacements.txt"

# Catches NEW mis-hearings of single-word vocabulary.txt terms that
# replacements.txt hasn't seen yet (e.g. "Santosh" misheard a 4th different
# way). Threshold is evidence-based: see flow/replacements.py. Off (None)
# disables fuzzy correction entirely; apply_replacements() still runs.
FUZZY_MATCH_THRESHOLD = 0.75

# ------------------------------------------------------------
# TEXT TO SPEECH
# ------------------------------------------------------------

PIPER_VOICE = "en_US-amy-medium"

# ------------------------------------------------------------
# LOCAL MODEL
# ------------------------------------------------------------

OLLAMA_MODEL = "gemma4:latest"

# ------------------------------------------------------------
# DICTATION: SMART CLEANUP (Mode 2, optional)
# ------------------------------------------------------------

# OFF by default: an explicit, narrow exception to "no LLM in the
# dictation pipeline" (see flow/text/smart.py's module docstring for why).
# Never required - falls back silently to the deterministic result if
# Ollama isn't running, the model below isn't pulled, it times out, or its
# output fails the guard.
SMART_CLEANUP_ENABLED = False

# Deliberately NOT OLLAMA_MODEL: that's sized for full assistant chat.
# This needs to answer well within SMART_CLEANUP_TIMEOUT, so pick something
# small, e.g. `ollama pull qwen2.5:1.5b` or `gemma2:2b`. Pull it yourself -
# Pinky never pulls models automatically.
SMART_CLEANUP_MODEL = "qwen2.5:1.5b"
SMART_CLEANUP_HOST = "http://127.0.0.1:11434"
SMART_CLEANUP_TIMEOUT = 4.0

# ------------------------------------------------------------
# ONLINE MODEL
# ------------------------------------------------------------

OPENROUTER_MODEL = "openrouter/free"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

# ------------------------------------------------------------
# WEB
# ------------------------------------------------------------

WEB_SEARCH_RESULTS = 5
WEB_TIMEOUT = 15

# ------------------------------------------------------------
# MEMORY
# ------------------------------------------------------------

MAX_CONVERSATION_MESSAGES = 20
MEMORY_ENABLED = True

# ------------------------------------------------------------
# BEHAVIOR
# ------------------------------------------------------------

REQUIRE_CONFIRMATION = True

# Allow Linux commands outside LinuxTool.SAFE_COMMANDS. Off unless ALLOW_SHELL=true in .env.
ALLOW_SHELL = os.getenv("ALLOW_SHELL", "false").strip().lower() == "true"

# Maximum characters kept from a single fetched web page.
WEB_READER_MAX_CHARS = 12000

# Maximum amount of search text passed to the LLM.
MAX_WEB_CONTEXT_CHARS = 12000
