import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


APP_NAME = "Pinky"
VERSION = "3.0.0"

# ------------------------------------------------------------
# AUDIO
# ------------------------------------------------------------

SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK_SIZE = 512
MIN_RECORDING_SECONDS = 0.3

# ------------------------------------------------------------
# SPEECH TO TEXT
# ------------------------------------------------------------

WHISPER_MODEL = "base"
WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = "int8"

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

# Maximum amount of search text passed to the LLM.
MAX_WEB_CONTEXT_CHARS = 12000
