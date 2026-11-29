"""Tests for text insertion backends/fallback chain."""

import subprocess
from unittest.mock import MagicMock, patch

import pytest

from flow.insert.clipboard import ClipboardInserter
from flow.insert.composite import CompositeInserter


def test_clipboard_copy_uses_wl_copy():
    inserter = ClipboardInserter()
    inserter.clipboard_tool = "wl-copy"
    with patch("subprocess.run") as mock_run:
        assert inserter.copy_to_clipboard("hello") is True
        args, kwargs = mock_run.call_args
        assert args[0] == ["wl-copy"]
        assert kwargs["input"] == b"hello"


def test_clipboard_copy_handles_error():
    inserter = ClipboardInserter()
    inserter.clipboard_tool = "xclip"
    with patch("subprocess.run", side_effect=subprocess.CalledProcessError(1, "xclip")):
        assert inserter.copy_to_clipboard("hello") is False


def test_clipboard_insert_copies_and_notifies():
    inserter = ClipboardInserter()
    inserter.clipboard_tool = "xclip"
    with patch.object(inserter, "copy_to_clipboard", return_value=True):
        with patch("subprocess.run") as mock_run:
            assert inserter.insert("hello world") is True
            assert "notify-send" in mock_run.call_args[0][0]


def test_composite_uses_primary_when_successful():
    primary = MagicMock(insert=MagicMock(return_value=True), __class__=type("P", (), {}))
    fallback = MagicMock(insert=MagicMock(return_value=True), copy_to_clipboard=MagicMock(return_value=True))
    composite = CompositeInserter(primary, fallback)
    assert composite.insert("hi") is True
    fallback.insert.assert_not_called()


def test_composite_falls_back_when_primary_fails():
    primary = MagicMock(insert=MagicMock(return_value=False), __class__=type("Portal", (), {}))
    fallback = MagicMock(insert=MagicMock(return_value=True), copy_to_clipboard=MagicMock(return_value=True))
    fallback.__class__.__name__ = "ClipboardInserter"
    composite = CompositeInserter(primary, fallback)
    assert composite.insert("hi") is True
    fallback.insert.assert_called_once()


def test_composite_falls_back_when_primary_raises():
    primary = MagicMock(insert=MagicMock(side_effect=RuntimeError("boom")), __class__=type("Portal", (), {}))
    fallback = MagicMock(insert=MagicMock(return_value=True), copy_to_clipboard=MagicMock(return_value=True))
    fallback.__class__.__name__ = "ClipboardInserter"
    composite = CompositeInserter(primary, fallback)
    assert composite.insert("hi") is True


def test_get_inserter_returns_composite():
    from flow.insert import get_inserter

    with patch("flow.insert.clipboard.ClipboardInserter") as mock_clip:
        mock_clip.return_value = MagicMock()
        with patch("flow.insert.portal.PortalInserter", side_effect=ImportError("no portal")):
            inserter = get_inserter()
    assert isinstance(inserter, CompositeInserter)


def test_clipboard_inserter_requires_tool():
    with patch.object(ClipboardInserter, "_find_clipboard_tool", return_value=None):
        with pytest.raises(ImportError):
            ClipboardInserter()
