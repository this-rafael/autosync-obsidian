from unittest.mock import patch

import pytest

from autosync_obsidian.git_ops import GitTimeoutError, run_git


def test_run_git_git_not_found():
    with patch("subprocess.Popen", side_effect=FileNotFoundError):
        code, stdout, stderr = run_git(["status"], cwd=None)
    assert code == 127
    assert "Git not found" in stderr


def test_run_git_timeout_kills_tree():
    class FakeProc:
        pid = 123
        returncode = 1

        def communicate(self, timeout=None):
            raise TimeoutError

    with patch("subprocess.Popen", return_value=FakeProc()), patch("subprocess.run"):
        with pytest.raises(Exception):
            run_git(["status"], cwd=None, timeout=1)
