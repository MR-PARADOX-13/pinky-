"""Tests for text insertion backends."""

import subprocess
from unittest.mock import Mock, patch, MagicMock

from flow.insert.clipboard import ClipboardInserter


def test_clipboard_find_tool_prefers_wl_copy():
    """wl-copy is preferred for Wayland."""
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock()

        result = ClipboardInserter._find_clipboard_tool()

        # First call should check for wl-copy
        assert mock_run.call_count >= 1
        assert "which" in mock_run.call_args_list[0][0][0]


def test_clipboard_copy_uses_wl_copy():
    """Uses wl-copy when available."""
    inserter = ClipboardInserter()
    inserter.clipboard_tool = "wl-copy"

    with patch("subprocess.run") as mock_run:
        result = inserter.copy_to_clipboard("hello")

        assert result is True
        mock_run.assert_called_once()
        args, kwargs = mock_run.call_args
        assert args[0] == ["wl-copy"]
        assert kwargs["input"] == b"hello"


def test_clipboard_copy_uses_xclip():
    """Uses xclip when available."""
    inserter = ClipboardInserter()
    inserter.clipboard_tool = "xclip"

    with patch("subprocess.run") as mock_run:
        result = inserter.copy_to_clipboard("hello")

        assert result is True
        mock_run.assert_called_once()
        args, kwargs = mock_run.call_args
        assert args[0] == ["xclip", "-selection", "clipboard"]


def test_clipboard_copy_handles_error():
    """Handles subprocess errors gracefully."""
    inserter = ClipboardInserter()
    inserter.clipboard_tool = "xclip"

    with patch("subprocess.run") as mock_run:
        mock_run.side_effect = subprocess.CalledProcessError(1, "xclip")

        result = inserter.copy_to_clipboard("hello")

        assert result is False


def test_clipboard_insert_copies_and_notifies():
    """insert() copies and shows notification."""
    inserter = ClipboardInserter()
    inserter.clipboard_tool = "xclip"

    with patch.object(inserter, "copy_to_clipboard", return_value=True):
        with patch("subprocess.run") as mock_run:
            result = inserter.insert("hello world")

            assert result is True
            # Should call notify-send
            assert mock_run.called
            args, kwargs = mock_run.call_args
            assert "notify-send" in args[0]
            assert "Pinky Flow" in args[0]


def test_clipboard_insert_fails_if_copy_fails():
    """insert() returns False if copy fails."""
    inserter = ClipboardInserter()

    with patch.object(inserter, "copy_to_clipboard", return_value=False):
        result = inserter.insert("hello")

        assert result is False


def test_clipboard_notify_silent_on_error():
    """Notification errors don't break insertion."""
    inserter = ClipboardInserter()
    inserter.clipboard_tool = "xclip"

    with patch.object(inserter, "copy_to_clipboard", return_value=True):
        with patch("subprocess.run") as mock_run:
            # First call succeeds (copy), second fails (notify)
            mock_run.side_effect = [
                MagicMock(),  # copy succeeds
                Exception("notify-send not found"),  # notify fails
            ]

            result = inserter.insert("hello")

            # Should still return True even if notify fails
            assert result is True


# Integration test: get_inserter() tries portal first (requires full setup)


def test_clipboard_inserter_requires_tool():
    """ClipboardInserter requires a clipboard tool."""
    with patch.object(
        ClipboardInserter, "_find_clipboard_tool", return_value=None
    ):
        try:
            ClipboardInserter()
            assert False, "Should have raised ImportError"
        except ImportError as e:
            assert "clipboard tool" in str(e)
