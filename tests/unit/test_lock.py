from pathlib import Path

from autosync_obsidian.lock import acquire_repo_lock, get_lock_path


def test_get_lock_path_hash(tmp_path: Path):
    lock_path = get_lock_path("C:/Repo/Test", tmp_path)
    assert lock_path.suffix == ".lock"


def test_acquire_repo_lock(tmp_path: Path):
    repo_path = "C:/Repo/Test"
    with acquire_repo_lock(repo_path, tmp_path, timeout=0):
        assert get_lock_path(repo_path, tmp_path).exists()
