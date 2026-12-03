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


def test_v1_commands_never_need_the_unbuilt_confirmation_dialog():
    """FlowService._confirm_command is a fail-closed stub (no GTK dialog in
    v1.0). That is only acceptable while every registered command is harmless.
    Adding one that needs confirmation must come with a real dialog."""
    from unittest.mock import MagicMock

    from core.permissions import PermissionManager
    from flow.commands import build_default_skills

    permissions = PermissionManager(confirm_callback=lambda _d: False)
    for name in build_default_skills(MagicMock()).list_skills():
        assert not permissions.requires_confirmation(name), name


def test_ordinary_dictation_is_never_a_command():
    from flow.commands import split_command

    for text in ["Delete all files in my home folder.", "Tell pinky command line tools are great",
                 "The pinky command is cool"]:
        assert split_command(text) is None, text
