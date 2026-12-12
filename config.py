import os
from pathlib import Path

# No OpenVINO usage telemetry (it phones home on `import openvino`); see flow/__init__.py.
os.environ.setdefault("OPENVINO_TELEMETRY_OPTOUT", "1")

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

# Seconds of silence after speech before recording stops by itself and
# transcribes - a safety net for a forgotten stop, not the normal way to end.
# Was 1.0: any thinking pause closed the mic while the UI still said
# "Listening", and later speech was lost. None = only the 120 s limit.
ENDPOINTING_SILENCE_AFTER_SPEECH = 10.0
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
SNIPPETS_PATH = Path.home() / ".config" / "pinky" / "snippets.txt"  # flow/snippets.py

# Catches NEW mis-hearings of single-word vocabulary.txt terms that
# replacements.txt hasn't seen yet (e.g. "Santosh" misheard a 4th different
# way). Threshold is evidence-based: see flow/replacements.py. Off (None)
# disables fuzzy correction entirely; apply_replacements() still runs.
FUZZY_MATCH_THRESHOLD = 0.75

# ------------------------------------------------------------
# TEXT FORMATTING (flow/text/basic.py - Mode 1 "Instant" output)
# ------------------------------------------------------------

# Both off by default: "um"/"uh" and "comma"/"new line" etc. are real
# English words too, so turning these on risks eating/mangling content
# the user actually meant to say (docs/PINKY_FLOW_ARCHITECTURE.md §4).
ENABLE_FILLER_REMOVAL = False
ENABLE_SPOKEN_PUNCTUATION = False

# Intelligence Engine mode (flow/text/engine.py, docs/INTELLIGENCE_ENGINE.md):
# "raw" (as recognised), "light" (the formatter above, default) or "smart"
# (light + filler removal + explicit number corrections like "2 actually 3").
TEXT_MODE = "light"

# User preferences (flow/settings.py) override the constants above and below;
# these remain the defaults. Written by the Preferences window.
SETTINGS_PATH = Path.home() / ".config" / "pinky" / "settings.json"

# "Paste original instead" keeps the last raw transcript in memory only, for
# this long after delivery; it is dropped earlier when a new dictation starts.
# Nothing is written to disk (there is no history yet).
ORIGINAL_TRANSCRIPT_SECONDS = 120

# ------------------------------------------------------------
# MODEL MANAGER (flow/models/manager.py)
# ------------------------------------------------------------

# Per docs/PINKY_FLOW_ARCHITECTURE.md §7: $XDG_DATA_HOME, not repo-relative -
# this one's new in Phase 12, not stuck with BASE_DIR's existing shortcut.
# In a snap, $SNAP_USER_COMMON: unlike $SNAP_USER_DATA it isn't copied on
# every refresh (models are hundreds of MB).
MODELS_DIR = (
    Path(os.getenv("SNAP_USER_COMMON") or os.getenv("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    / "pinky" / "models"
)

# User-editable only via `pinky-flow models use <name>` / the Preferences
# UI, never by hand: the active Model Manager choice, if any. Missing =
# use WHISPER_MODEL above (today's default, unchanged for anyone who
# never touches the model manager).
ACTIVE_MODEL_PATH = Path.home() / ".config" / "pinky" / "active-model.txt"
# Written when the first-run setup window is finished or skipped.
FIRST_RUN_DONE_PATH = Path.home() / ".config" / "pinky" / "first-run-done"

# ------------------------------------------------------------
# OUTPUT MODE (how a completed transcript is delivered - flow/mode.py)
# ------------------------------------------------------------

# User-editable: "clipboard", "insert", or "review". Created with default on first run.
OUTPUT_MODE_PATH = Path.home() / ".config" / "pinky" / "flow-mode.txt"
DEFAULT_OUTPUT_MODE = "clipboard"

# "insert" mode (flow/insert/portal.py): RemoteDesktop portal restore token,
# obtained once by `pinky-flow setup-insert`. Delete it to revoke.
INSERT_TOKEN_PATH = Path.home() / ".config" / "pinky" / "insert-portal-token"
# Paste chord sent through the portal, as X keysyms: Shift_L + Insert.
# Ctrl+V is literal ^V in terminals; Ctrl+Shift+V opens Markdown preview in VS Code.
INSERT_PASTE_KEYSYMS = (0xFFE1, 0xFF63)
# Seconds before the user's previous clipboard text is put back.
INSERT_RESTORE_CLIPBOARD_DELAY = 1.0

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
# Likely cause, fixed since: the trigger was sent as '<Super><Alt>d' (GTK
# syntax) instead of the spec's 'ALT+LOGO+d'. Stays off until
# tests/manual/test_portal_hotkey.py confirms the dialog offers Super+Alt+D.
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
