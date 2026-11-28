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
# OUTPUT MODE (how a completed transcript is delivered - flow/mode.py)
# ------------------------------------------------------------

# User-editable: "clipboard" or "review". Created with the default on first run.
OUTPUT_MODE_PATH = Path.home() / ".config" / "pinky" / "flow-mode.txt"
DEFAULT_OUTPUT_MODE = "clipboard"

# ------------------------------------------------------------
# HOTKEY (flow/hotkeys/)
# ------------------------------------------------------------

# Debounce window for the global-shortcut Activated signal: a second
# firing within this many seconds of the last one is ignored (key
# repeat / duplicate portal delivery), so a double-tap can't start a
# new recording before the previous transcript has been delivered.
HOTKEY_DEBOUNCE_SECONDS = 0.3

# Default preferred trigger offered to the portal for the "toggle" action.
# The user can rebind it in GNOME Settings -> Keyboard -> Shortcuts.
HOTKEY_DEFAULT_TRIGGER = "<Super><Alt>d"

# Off by default on this machine: confirmed live that this GNOME
# version's GlobalShortcuts portal backend ignores HOTKEY_DEFAULT_TRIGGER
# and silently binds Ctrl+D instead, which conflicts with terminal EOF
# (Ctrl+D closes shells/REPLs). With this False, the service skips the
# portal entirely and the real hotkey comes only from the gsettings
# custom shortcut installed by scripts/flow/install-hotkey-fallback.sh
# (bound to HOTKEY_DEFAULT_TRIGGER there, and it DOES honor that key).
#
# To remove an existing Ctrl+D portal binding: restarting the service
# (`systemctl --user restart pinky-flow.service`) closes its old
# GlobalShortcuts session, which releases that session's shortcuts
# automatically - this is also what happens the first time you restart
# after flipping this flag to False. If a binding ever survives that
# (shouldn't, per the portal spec, but GNOME's GlobalShortcuts support
# is new enough to have rough edges - see the CreateSession crash fixed
# in flow/hotkeys/portal.py), the only broader reset is restarting the
# portal backends themselves: `systemctl --user restart
# xdg-desktop-portal xdg-desktop-portal-gnome` (drops every app's
# portal sessions, not just this one).
#
# Flip back to True only after confirming on this machine that
# BindShortcuts honors a trigger that doesn't collide with something
# like terminal EOF.
HOTKEY_ENABLE_PORTAL = False

# Written by the running service after it registers (or fails to) a
# hotkey, so `pinky-flow diagnose` - a separate, possibly offline
# process - can report the real trigger without a D-Bus round trip.
HOTKEY_STATUS_PATH = Path.home() / ".config" / "pinky" / "hotkey-status.json"

# ------------------------------------------------------------
# TEXT TO SPEECH
# ------------------------------------------------------------

PIPER_VOICE = "en_US-amy-medium"

# ------------------------------------------------------------
# LOCAL MODEL
# ------------------------------------------------------------

OLLAMA_MODEL = "gemma4:latest"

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
