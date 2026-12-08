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


# --- RemoteDesktop portal paste (flow/insert/portal.py) ---------------------

from flow.insert.portal import PortalInserter, load_token, save_token  # noqa: E402


class FakeClipboard:
    def __init__(self, previous="old clipboard"):
        self.previous = previous
        self.copies = []

    def read_clipboard(self):
        return self.previous

    def copy_to_clipboard(self, text, primary=False):
        self.copies.append((text, primary))
        return True


class FakeSession:
    instances = []

    def __init__(self, fail=None):
        self.fail = fail
        self.pressed = []
        self.closed = False
        FakeSession.instances.append(self)

    def start(self, token):
        if self.fail:
            raise RuntimeError(self.fail)
        self.token_in = token
        return "new-token"

    def press(self, keysyms):
        self.pressed.append(keysyms)

    def close(self):
        self.closed = True


def _portal(tmp_path, token="tok", clipboard=None, fail=None, sensitive=False):
    path = tmp_path / "token"
    if token:
        save_token(token, path)
    FakeSession.instances = []
    inserter = PortalInserter(
        clipboard=clipboard or FakeClipboard(),
        session_factory=lambda: FakeSession(fail),
        token_path=path,
        is_sensitive=lambda: sensitive,
    )
    return inserter, path


def test_portal_never_prompts_without_a_saved_token(tmp_path):
    inserter, _ = _portal(tmp_path, token=None)
    assert inserter.insert("hi") is False
    assert "setup-insert" in inserter.last_failure
    assert FakeSession.instances == []  # no session = no permission dialog mid-dictation


def test_portal_pastes_via_both_selections_and_rotates_token(tmp_path):
    from config import INSERT_PASTE_KEYSYMS

    clipboard = FakeClipboard()
    inserter, path = _portal(tmp_path, clipboard=clipboard)
    text = "héllo ✓\nline two `code` https://x.y/a_b"
    with patch("flow.insert.portal.time.sleep"):
        assert inserter.insert(text) is True
    session = FakeSession.instances[0]
    assert session.token_in == "tok"
    assert session.pressed == [list(INSERT_PASTE_KEYSYMS)]
    assert session.closed
    assert clipboard.copies[0] == (text, True)  # exact text, CLIPBOARD + PRIMARY
    assert load_token(path) == "new-token"
    assert path.stat().st_mode & 0o777 == 0o600


def test_portal_restores_previous_clipboard_text(tmp_path):
    clipboard = FakeClipboard(previous="keep me")
    inserter, _ = _portal(tmp_path, clipboard=clipboard)
    with patch("flow.insert.portal.time.sleep"), patch("flow.insert.portal.threading.Timer") as timer:
        assert inserter.insert("dictated") is True
    _delay, func, args = timer.call_args[0]
    func(*args)
    assert clipboard.copies[-1] == ("keep me", False)


def test_portal_skips_password_fields(tmp_path):
    clipboard = FakeClipboard()
    inserter, _ = _portal(tmp_path, clipboard=clipboard, sensitive=True)
    assert inserter.insert("secret") is False
    assert "password" in inserter.last_failure
    assert clipboard.copies == [] and FakeSession.instances == []


def test_portal_failure_is_reported_and_session_closed(tmp_path):
    inserter, _ = _portal(tmp_path, fail="denied (code 1)")
    with patch("flow.insert.portal.time.sleep"):
        assert inserter.insert("hi") is False
    assert "denied" in inserter.last_failure
    assert FakeSession.instances[0].closed


def test_composite_tells_the_user_why_it_fell_back():
    primary = MagicMock(insert=MagicMock(return_value=False), last_failure="not set up")
    fallback = MagicMock(insert=MagicMock(return_value=True))
    assert CompositeInserter(primary, fallback).insert("hi") is True
    fallback.insert.assert_called_once_with("hi", reason="not set up")


def test_clipboard_read_skips_images():
    inserter = ClipboardInserter()
    inserter.clipboard_tool = "wl-copy"
    types = MagicMock(stdout="image/png\ntext/plain\n", returncode=0)
    with patch("subprocess.run", return_value=types):
        assert inserter.read_clipboard() is None


def test_clipboard_read_returns_text():
    inserter = ClipboardInserter()
    inserter.clipboard_tool = "wl-copy"
    responses = [MagicMock(stdout="text/plain;charset=utf-8\n"), MagicMock(stdout="ü\n".encode(), returncode=0)]
    with patch("subprocess.run", side_effect=responses):
        assert inserter.read_clipboard() == "ü\n"


def test_clipboard_copy_primary_sets_both_selections():
    inserter = ClipboardInserter()
    inserter.clipboard_tool = "wl-copy"
    with patch("subprocess.run") as run:
        assert inserter.copy_to_clipboard("x", primary=True)
    assert [c[0][0] for c in run.call_args_list] == [["wl-copy"], ["wl-copy", "--primary"]]


def test_saved_token_is_private_from_creation(tmp_path):
    import os, stat
    path = tmp_path / "token"
    old = os.umask(0o022)
    try:
        save_token("secret", path)
    finally:
        os.umask(old)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert load_token(path) == "secret"
