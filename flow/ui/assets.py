"""Resolve bundled UI assets (icons, animation) from source tree or install."""

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]


def asset_path(*parts: str) -> Path | None:
    path = _ROOT.joinpath(*parts)
    return path if path.exists() else None


def icon_path() -> Path | None:
    for rel in (
        ("assets", "icons", "pinky-flow.png"),
        ("assets", "icons", "hicolor", "256x256", "apps", "io.github.pinky.FlowUI.png"),
        ("assets", "reference", "iconref.png"),
        ("iconref.png",),
    ):
        path = asset_path(*rel)
        if path:
            return path
    return None


def animation_path() -> Path | None:
    for rel in (
        ("assets", "animation", "animationref.mp4"),
        ("animationref.mp4",),
    ):
        path = asset_path(*rel)
        if path:
            return path
    return None
