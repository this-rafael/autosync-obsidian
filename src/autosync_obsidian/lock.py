import hashlib
from contextlib import contextmanager
from pathlib import Path

from filelock import FileLock



def get_lock_path(repo_path: str, locks_dir: str | Path) -> Path:
    normalized = repo_path.lower().encode("utf-8")
    lock_name = f"{hashlib.md5(normalized).hexdigest()}.lock"
    return Path(locks_dir) / lock_name


@contextmanager
def acquire_repo_lock(repo_path: str, locks_dir: str | Path, timeout: int = 0):
    lock_path = get_lock_path(repo_path, locks_dir)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock = FileLock(str(lock_path), timeout=timeout)
    with lock:
        yield lock_path
