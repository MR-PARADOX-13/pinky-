from unittest.mock import MagicMock

from core.skill_manager import SkillManager
from flow.commands import build_default_skills, match_skill, split_command


def test_split_command_recognizes_prefix():
    assert split_command("pinky command switch to review mode") == "switch to review mode"


def test_split_command_case_insensitive_and_punctuated():
    assert split_command("Pinky Command, switch to review mode") == "switch to review mode"


def test_split_command_returns_none_for_plain_dictation():
    assert split_command("delete all files") is None
    assert split_command("pinky commander is a good movie") is None


def test_match_skill_finds_registered_phrase():
    skills = SkillManager()
    skills.register("switch to review mode", "desc", lambda: None)

    assert match_skill("please switch to review mode now", skills) == "switch to review mode"


def test_match_skill_returns_none_for_unregistered_phrase():
    skills = SkillManager()
    skills.register("switch to review mode", "desc", lambda: None)

    assert match_skill("delete all files", skills) is None


def test_build_default_skills_switches_mode_via_service():
    service = MagicMock()
    skills = build_default_skills(service)

    skills.execute("switch to review mode")
    service.SetMode.assert_called_once_with("review")

    skills.execute("switch to clipboard mode")
    service.SetMode.assert_called_with("clipboard")
