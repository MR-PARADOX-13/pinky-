"""Static checks of the snap recipe: what can be verified without snapcraft or root."""

import configparser
import re
import tomllib
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SNAP = yaml.safe_load((ROOT / "snap" / "snapcraft.yaml").read_text())


def _pins(path: Path) -> dict:
    lines = [l.strip() for l in path.read_text().splitlines() if l.strip() and not l.startswith("#")]
    return dict(l.lower().split("==") for l in lines)


def test_strict_core24_for_amd64_and_arm64():
    assert SNAP["confinement"] == "strict" and SNAP["base"] == "core24"
    assert set(SNAP["platforms"]) == {"amd64", "arm64"}


def test_service_has_no_network_and_runs_in_the_user_session():
    service = SNAP["apps"]["pinky-flow-service"]
    assert service["daemon-scope"] == "user"
    assert "network" not in service["plugs"]
    assert "pinky-flow-dbus" in service["slots"]
    assert SNAP["slots"]["pinky-flow-dbus"]["name"] == "io.github.pinky.Flow"


def test_commands_match_pyproject_entry_points():
    scripts = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["scripts"]
    for app in SNAP["apps"].values():
        assert app["command"].removeprefix("bin/") in scripts


def test_referenced_files_exist():
    assert (ROOT / SNAP["icon"]).is_file()
    part = SNAP["parts"]["pinky"]
    for path in part["python-requirements"] + part["python-constraints"]:
        assert (ROOT / path).is_file(), path
    for staged in SNAP["parts"]["assets"]["stage"]:
        assert (ROOT / staged).exists(), staged


def test_every_dependency_is_pinned_and_consistent():
    constraints = _pins(ROOT / "snap" / "constraints.txt")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    direct = project["dependencies"] + project["optional-dependencies"]["dbus"]
    for requirement in direct:
        name, version = requirement.lower().split("==")
        assert constraints.get(name) == version, requirement
    for name, version in _pins(ROOT / "snap" / "requirements.txt").items():
        assert constraints.get(name) == version
    assert all(re.fullmatch(r"[0-9][0-9a-z.]*", v) for v in constraints.values())


def test_desktop_entry_launches_the_snapped_ui():
    entry = configparser.ConfigParser(interpolation=None)
    entry.read(ROOT / "snap" / "gui" / "pinky-flow-ui.desktop")
    section = entry["Desktop Entry"]
    assert section["Exec"] == f"{SNAP['name']}.pinky-flow-ui"
    assert section["Icon"] == "${SNAP}/meta/gui/icon.png"
