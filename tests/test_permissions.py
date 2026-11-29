from unittest.mock import patch

from core.permissions import PermissionManager


def test_confirm_uses_input_by_default():
    """Existing behavior (tools/linux.py constructs PermissionManager()
    with no args) must be unchanged."""
    manager = PermissionManager()

    with patch("builtins.input", return_value="y"):
        assert manager.confirm("do the thing") is True

    with patch("builtins.input", return_value="n"):
        assert manager.confirm("do the thing") is False


def test_confirm_uses_injected_callback_instead_of_input():
    """flow/service.py injects a callback since there's no terminal in
    a D-Bus service - confirm() must use it, never fall back to input()."""
    manager = PermissionManager(confirm_callback=lambda description: description == "yes please")

    with patch("builtins.input") as mock_input:
        assert manager.confirm("yes please") is True
        assert manager.confirm("no thanks") is False
        mock_input.assert_not_called()


def test_requires_confirmation_unaffected_by_callback_injection():
    manager = PermissionManager(confirm_callback=lambda description: True)

    assert manager.requires_confirmation("rm -rf /tmp/x") is True
    assert manager.requires_confirmation("switch to review mode") is False
