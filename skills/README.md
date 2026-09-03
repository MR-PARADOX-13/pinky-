# Pinky Skills

Pinky uses a modular skill architecture.

Current capability families:

- General conversation
- Web search
- Web reading
- Local file search
- PDF extraction
- Calculator
- System monitoring
- Linux commands
- Clipboard
- Screenshot
- Camera/OpenCV
- Persistent memory
- Tasks
- Notes
- Timers
- Date/time
- News/RSS
- Online/offline AI routing
- Voice input
- Voice output

The `skills/` directory is the extension point for future skills.

New skills should be implemented as independent modules and
registered through Pinky's skill manager rather than modifying
the entire application.
