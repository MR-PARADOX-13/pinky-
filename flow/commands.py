"""Command mode (Mode 3, Phase 10): a spoken prefix ("pinky command …")
routes a transcript to a registered skill instead of normal dictation
delivery (docs/PINKY_FLOW_ARCHITECTURE.md §4).

Matching is deterministic (exact skill-name phrase match) - no LLM, no
PinkyOrchestrator fallback (see ROADMAP.md's "Not planned": no Ollama,
no external API key, anywhere in Flow). An utterance that doesn't match
a registered skill is delivered as plain dictated text, completely
unchanged - the same code path as if it had never been recognised as a
command attempt at all - so a destructive-sounding phrase like "pinky
command delete all files" can never reach anything more than the
clipboard.
"""

import re
from typing import Optional

from core.skill_manager import SkillManager

COMMAND_PREFIX = "pinky command"

_PREFIX = re.compile(r"^\s*" + re.escape(COMMAND_PREFIX) + r"\b[\s,:]*", re.IGNORECASE)


def split_command(text: str) -> Optional[str]:
    """Returns the text after the "pinky command" prefix, or None if
    `text` isn't a command-mode utterance (normal dictation)."""
    match = _PREFIX.match(text)
    return text[match.end():].strip() if match else None


def match_skill(command_text: str, skills: SkillManager) -> Optional[str]:
    """The first registered skill whose name appears as a whole phrase
    in `command_text` (case-insensitive substring) - deterministic, no
    fuzzy/LLM matching, so an unmatched phrase can never silently
    trigger the wrong one."""
    normalized = command_text.lower()
    for name in skills.list_skills():
        if name.lower() in normalized:
            return name
    return None


def build_default_skills(service) -> SkillManager:
    """Flow's own built-in voice commands - mode switches only.
    `tools/linux.py`'s LinuxTool (the chat agent's shell access) is
    deliberately not exposed here: command mode's safety guarantee is
    that nothing it can match touches the filesystem or a shell at
    all, not that PermissionManager catches it after the fact."""
    skills = SkillManager()
    skills.register(
        "switch to review mode",
        "Review transcripts before they're copied or inserted.",
        lambda: service.SetMode("review"),
    )
    skills.register(
        "switch to clipboard mode",
        "Copy transcripts to the clipboard automatically.",
        lambda: service.SetMode("clipboard"),
    )
    return skills
