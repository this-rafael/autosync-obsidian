import pytest

from autosync_obsidian.cli import parse_args


@pytest.mark.parametrize("mode", ["login", "exit", "install", "uninstall"])
def test_parse_args_valid_modes(mode: str):
    assert parse_args([mode]) == mode


def test_parse_args_invalid_mode():
    with pytest.raises(SystemExit) as exc:
        parse_args(["foo"])
    assert exc.value.code == 2
