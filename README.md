# 💗 Pinky V3

Hybrid local/online AI voice assistant.

## Core

- Faster-Whisper STT
- Piper TTS
- Ollama
- OpenRouter
- Automatic online/offline routing
- Conversation memory
- SQLite persistent memory
- Request planner

## Tools

- Web search
- Web page extraction
- Local file search
- PDF reading
- Calculator
- System information
- Linux command layer
- Clipboard
- Screenshot
- Camera/OpenCV
- Tasks
- Notes
- Timers
- Date/time
- RSS/news

## Directories

data/documents
data/downloads
data/screenshots

memory/
logs/

skills/

## Run

./start_pinky.sh

or:

pinky

## Security

Pinky does NOT have unrestricted shell execution by default.

ALLOW_SHELL=false

Dangerous commands require confirmation.

## Online AI

Set:

OPENROUTER_API_KEY=...

inside .env

Do not commit .env.

## Offline AI

Ollama:

gemma4:latest
